#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SPECTRAL CLUSTERING STAT-ARB -- multi-view spectral clustering + OU entry/exit.

SOURCE:
  - Paper/site: Raymond Leung's stat-arb grid, written up by Aligrithm
    (Sep 2026), "Stat-Arb Is a Clustering Problem: Multi-View Spectral
    > Any Signal".
  - URL: https://aligrithm.com/stat-arb-is-a-clustering-problem-multi-view-spectral-any-signal/
  - Replication status: LABELED RECONSTRUCTION (simplified clustering).
    The article is a practitioner write-up of Leung's experiment grid,
    not a formal paper; exact code was not published. We implement the
    described best book's structure with documented simplifications.
  - Published figures: on S&P 500 names 2000-2022, the best book
    (multi-view co-regularized spectral clustering, 25 clusters, plain
    long-short spread, Ornstein-Uhlenbeck entry/exit, 5bps charged per
    leg at entry and exit) reports Sharpe 0.830 after costs, +2.7%/yr
    mean excess return, 7.0% max drawdown (pre-cost Sharpe 1.166).
    For comparison, the best single-view book managed Sharpe 0.495 and
    the best distance-method book 0.187.
  - What we implemented: monthly rebalance on point-in-time S&P 500
    members; multi-view affinity = 0.6 * price-correlation affinity +
    0.4 * fundamentals RBF affinity; sklearn spectral clustering with
    25 clusters (precomputed affinity); within each cluster, z-score of
    the 60-day residual vs the equal-weight cluster index; long the
    laggard (z <= -2), short the leader (z >= +2), dollar-neutral
    50/50 gross; OU-style exit at |z| < 0.5; next-open execution with
    5bps half-turnover cost to match the paper's cost assumption.
  - Validation: run `python3 strategy_spectralarb.py`; per-mode CSV at
    data/spectralarb_validation.csv. OBSERVED (2016-03-01 ->
    2026-10-09, after 5bps/leg costs): CAGR -3.31%, Sharpe -0.23,
    MaxDD -50.33% -- does NOT replicate the published Sharpe 0.83;
    kept as a documented negative (see DRAWDOWN ANATOMY). Deterministic
    since the 2026-11-15 fix (sorted `ok_price` in `_cluster_month`;
    two runner trials bit-identical: CAGR -3.31%, runner Sharpe -0.28,
    MaxDD -50.33%). Pre-fix figures (-2.42%/-0.16/-45.74% and the
    -2.08%/-3.02%/-3.61% trial draws) were individual seed-draws of a
    nondeterministic book, not comparable baselines.
  - Our deviations (all labeled): (1) plain spectral clustering on a
    blended affinity, not co-regularized multi-view spectral
    clustering; (2) daily bars, not the paper's intraday feature menu;
    (3) monthly rebalance, not daily; (4) 60-day residual z-score as
    the OU proxy, not a fitted Ornstein-Uhlenbeck process; (5) no
    beta-neutralization of the spread; (6) different window
    (2017-01 -> 2026-09, limited by PIT fundamental coverage starting
    2016-01) vs the paper's 2000-2022; (7) equal-weight legs, no
    signal-magnitude weighting.

ALGORITHM INTUITION:
  Stat-arb is a clustering problem: the edge is finding the right
  groups, not the right signal. Stocks that comove (price view) and
  look alike fundamentally (fundamentals view) form an economic
  neighborhood; within a neighborhood, relative-price deviations
  mean-revert as arbitrageurs trade them back in line. Multi-view
  spectral clustering finds neighborhoods that are coherent on both
  views at once -- purer than price-only clusters, which mix
  fundamentally unrelated names that happened to correlate. The OU
  entry/exit then trades the classic laggard/leader convergence
  inside each neighborhood, dollar-neutral so the book is a pure
  relative-value bet.

WHEN IT WORKS:
  Essentially never in our window: only 2 of 10 full years positive
  (2019 +10.0%, 2023 +5.5%), monthly hit rate 48.0%, mean -0.23%/mo.
  The best month (+9.6%, Jul 2026) and the Apr 2020 bounce (+6.1%)
  show the mean-reversion logic can fire -- but wins are drowned by
  the structural drift. If this specification works anywhere, it is in
  a pre-2015, less-crowded stat-arb regime like the paper's 2000-2022
  window, not in 2016-2026.
  [observed -- see DRAWDOWN ANATOMY]

WHEN IT DOESN'T:
  Almost the entire 2016-2026 window. The book carries a persistent
  structural tilt: long 60-day laggards / short 60-day leaders
  aggregates to a short-momentum (long value/loser, short
  growth/winner) book, and 2016-2026 was a momentum-dominated decade
  -- the "dislocations" kept drifting instead of reverting. Mar 2020
  (-9.8%, worst month): the quant quake -- shorts (tech leaders) ripped
  while longs (cyclical laggards) collapsed, correlations went to 1
  and clusters lost meaning. 2025 (-13.4%, worst year) and the long
  2020-06 -> 2026-06 grind (-50.33% MaxDD) show the bleed is chronic,
  not episodic: at 4.69x annual turnover and 5bps/leg, costs compound
  the negative drift.
  [observed -- see DRAWDOWN ANATOMY]

PAPER-UNIQUE ITEMS:
  - 25 clusters (the paper's best-book choice), multi-view affinity
    (price correlation + fundamentals RBF), plain long-short spread
    per cluster, OU-style entry/exit (|z| >= 2 in, |z| < 0.5 out).
  - Dollar-neutral 50/50 gross legs; 5bps per leg at entry and exit
    (implemented as gamma=0.0005 half-turnover cost in the shared
    next-open engine).
  - Execution accounting (fixed 2026-11-14 per #177): run() now uses
    the same costed next-open engine as run_spectralarb()/main(), so
    the runner reproduces the costed equity of the CURRENT run to
    machine precision instead of an uncosted close-to-close path.
    Determinism (fixed 2026-11-15): `_cluster_month` sorts `ok_price`,
    so the affinity-matrix row order no longer depends on the process
    hash seed -- two runner trials on the same data are bit-identical
    (see docs/specs/strategy_spectralarb.md §9 item 8). Pre-fix
    figures were individual seed-draws and are not comparable. The runner-facing
    X_d encodes the EXACT honest daily return into X_d so the library
    runner's (B.shift(1)*(X-1)) reproduces the simulated equity to
    machine precision. The book is dollar-neutral on every invested
    month, so a uniform X (which contributes 0 to the runner's
    weighted sum when sum(B) == 0) is impossible; the minimum-norm
    B-proportional encoding X_i = 1 + R*b_i/sum(b_j^2) is used
    instead — same issue class as #165 (nr7 fill-aware X), generalized
    for a zero-net book.
  - Rebuilt monthly on point-in-time S&P 500 membership -- no
    survivorship bias in the universe.

DRAWDOWN ANATOMY (observed, run `python3 strategy_spectralarb.py`):
  - Episode: Mar 2020 quant quake -- worst month -9.8%.
    Cause: flash crash; correlations spiked toward 1 and the
    fundamentally-similar neighborhoods stopped behaving as
    neighborhoods.
    Mechanism: the book was long 60-day laggards (cyclicals/value,
    which collapsed) and short 60-day leaders (tech, which ripped on
    the rebound bid) -- exactly the wrong side of the dislocation.
    Lesson: cluster mean-reversion assumes dislocations are noise;
    when the "dislocation" is insolvency/liquidity repricing, fading
    it is catching a falling knife.
  - Episode: 2020-06-08 -> 2026-06-22 grind -- MaxDD -50.33%.
    Cause: chronic, not episodic. Six years of negative drift.
    Mechanism: the long-laggard/short-leader construction is a
    structural short-momentum tilt; 2016-2026 rewarded momentum, so
    residuals trended instead of reverting. Monthly rebalancing at
    4.69x annual turnover with 5bps/leg costs compounded the bleed.
    Only 2019 (+10.0%) and 2023 (+5.5%) were positive years.
    Recovery: none within the window (trough 2026-06-22, series end
    2026-10-09).
    Lesson: the paper's edge (Sharpe 0.83, 2000-2022) does not survive
    our simplifications on 2016-2026 -- simplified clustering, monthly
    (not daily) rebalance, no beta neutralization, and a crowded,
    momentum-dominated regime. Keep as a documented negative; do NOT
    promote this specification.
  - Verdict: LABELED RECONSTRUCTION that FAILS TO REPLICATE the
    published Sharpe 0.83 on our window (-0.23 realized). The gap is
    plausibly window + simplification + regime decay, in unknown
    proportions -- do not tune parameters against this sample to
    close it.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "spectralarb")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/spectralarb_validation.csv (written by __main__),
    data/spectralarb_rebalance_diag.csv (per-rebalance diagnostics),
    data/spectralarb_book.parquet (monthly target weights),
    data/spectralarb_equity.parquet (costed equity series)
  - Plots: plots/ (dashboard PNGs)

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
import warnings

import numpy as np
import pandas as pd
from sklearn.cluster import SpectralClustering

import stock_pit
from algo import Algo
from data.investable_universe import members_on
from stock_pit import execute_next_open, metrics

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [
        "fundamentals_ttm_pit.parquet",
        "spectralarb_book.parquet",
        "spectralarb_equity.parquet",
    ],
    "csv": ["spectralarb_rebalance_diag.csv", "spectralarb_validation.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

# --- Spec / paper parameters ---
N_CLUSTERS = 25  # paper's best-book cluster count
PRICE_WEIGHT = 0.6  # multi-view blend: price view weight
FUND_WEIGHT = 0.4  # multi-view blend: fundamentals view weight
PRICE_WINDOW = 252  # trading days for the correlation view
RESID_WINDOW = 60  # trading days for the OU-residual z-score
ENTRY_Z = 2.0  # OU entry: |z| >= 2
EXIT_Z = 0.5  # OU exit: |z| < 0.5
MAX_PER_SIDE_CLUSTER = 10  # cap names per side per cluster
GAMMA = 0.0005  # 5bps half-turnover cost (paper's cost assumption)
MIN_PRICE_OBS = 200  # min valid daily obs in the price window
MIN_CLUSTER_SIZE = 4

SPECTRALARB_MODE_REGISTRY = {
    "spectralarb": {
        "label": ("Multi-view spectral clustering stat-arb (25 clusters, OU z-score entry/exit, dollar-neutral)"),
        "citation": (
            "Labeled reconstruction of Aligrithm/Leung (Sep 2026): "
            "multi-view spectral clustering, 25 clusters, long-short "
            "spread, OU entry/exit. Simplified: blended affinity, "
            "monthly rebalance, 60-day residual z-score."
        ),
    },
}
MODE_REGISTRY = SPECTRALARB_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"SpectralArb": ["spectralarb"]}


# ============================================================
# DATA
# ============================================================
def _load_price_panels():
    closes, opens = stock_pit.load_ohlcv()
    return closes.sort_index(), opens.sort_index()


def _load_fundamentals():
    """PIT TTM fundamentals: DataFrame indexed by month-end, columns
    (field, ticker)."""
    f = pd.read_parquet(os.path.join(DATA, "fundamentals_ttm_pit.parquet"))
    return f.sort_index()


def _month_ends(closes):
    idx = closes.index
    me = idx.to_series().groupby(idx.to_period("M")).tail(1)
    return me.sort_values()


def _fund_features(fund, fund_month, tickers, closes, T):
    """Cross-sectional fundamental feature matrix (PIT) for `tickers`.

    Features: log market cap, EBITDA margin, ROE, leverage, cash ratio.
    Returns DataFrame indexed by ticker (rows with any missing dropped).
    """
    row = {}
    px_t = closes.loc[T]
    for field in ("rev_ttm", "ebitda_ttm", "ni_ttm", "equity", "ta", "debt", "cash", "shares"):
        try:
            row[field] = fund.loc[fund_month, (field, slice(None))]
        except KeyError:
            return pd.DataFrame()
    feat = pd.DataFrame(row)
    # row Series carry a (field, ticker) MultiIndex; pivot each field
    # down to ticker level (a naive DataFrame(dict) would leave each
    # column populated only on its own (field, ticker) rows).
    tickers_all = set()
    pivoted = {}
    for field, ser in row.items():
        ser = ser.copy()
        ser.index = ser.index.get_level_values(-1)
        ser = ser[~ser.index.duplicated(keep="last")]
        pivoted[field] = ser
        tickers_all |= set(ser.index)
    feat = pd.DataFrame(pivoted, index=sorted(tickers_all))
    feat = feat.reindex(tickers)
    with np.errstate(divide="ignore", invalid="ignore"):
        out = pd.DataFrame(index=feat.index)
        out["log_mcap"] = np.log(feat["shares"].astype(float) * px_t.reindex(feat.index).astype(float))
        out["ebitda_margin"] = feat["ebitda_ttm"].astype(float) / feat["rev_ttm"].astype(float)
        out["roe"] = feat["ni_ttm"].astype(float) / feat["equity"].astype(float)
        out["leverage"] = feat["debt"].astype(float) / feat["ta"].astype(float)
        out["cash_ratio"] = feat["cash"].astype(float) / feat["ta"].astype(float)
    out = out.replace([np.inf, -np.inf], np.nan).dropna()
    # Sanity screens (avoid garbage ratios).
    out = out[
        (out["ebitda_margin"].abs() < 5)
        & (out["roe"].abs() < 5)
        & (out["leverage"] >= 0)
        & (out["leverage"] < 5)
        & (out["cash_ratio"] >= 0)
    ]
    return out


def _rbf_affinity(X):
    """RBF affinity on cross-sectionally standardized features."""
    Z = (X - X.mean()) / X.std(ddof=0).replace(0, 1)
    Z = Z.values
    d2 = ((Z[:, None, :] - Z[None, :, :]) ** 2).sum(-1)
    gamma = 1.0 / Z.shape[1]
    return np.exp(-gamma * d2)


# ============================================================
# MONTHLY SIGNAL
# ============================================================
def _cluster_month(T, closes, fund, fund_months, prev_pos):
    """Target weights (long + / short -) for month-end T.

    prev_pos: dict ticker -> +1 (long) / -1 (short) held into T, for
    OU-style exit persistence.
    Returns (weights Series over closes.columns, diagnostics dict).
    """
    tickers = list(closes.columns)
    w = pd.Series(0.0, index=tickers)
    diag = {"n_candidates": 0, "n_clusters": 0, "n_long": 0, "n_short": 0}

    members = set(members_on("sp500", T.date().isoformat()))
    if not members:
        return w, diag

    # --- Price view: 252d daily returns, PIT (strictly up to T) ---
    hist = closes.loc[:T].iloc[-PRICE_WINDOW:]
    if len(hist) < MIN_PRICE_OBS:
        return w, diag
    rets = np.log(hist / hist.shift(1)).iloc[1:]
    # Sorted (not set order): members is a set, and iterating it would make
    # the affinity-matrix row order depend on the process hash seed
    # (PYTHONHASHSEED), so the book varied run-to-run. Sorting pins a
    # deterministic order; SpectralClustering has a fixed random_state.
    ok_price = [t for t in sorted(members) if t in rets.columns and rets[t].notna().sum() >= MIN_PRICE_OBS]
    if len(ok_price) < 2 * N_CLUSTERS:
        return w, diag

    # --- Fundamentals view (PIT month <= T) ---
    fm = fund_months[fund_months <= T.normalize()]
    if len(fm) == 0:
        return w, diag
    fund_month = fm.max()
    feat = _fund_features(fund, fund_month, ok_price, closes, T)
    cands = [t for t in feat.index if t in ok_price]
    if len(cands) < 2 * N_CLUSTERS:
        return w, diag
    diag["n_candidates"] = len(cands)

    # --- Multi-view affinity ---
    R = rets[cands]
    corr = R.corr().values
    corr = np.nan_to_num(corr, nan=0.0)
    A_price = np.clip(corr, 0.0, 1.0)
    A_fund = _rbf_affinity(feat.loc[cands])
    A = PRICE_WEIGHT * A_price + FUND_WEIGHT * A_fund
    np.fill_diagonal(A, 0.0)

    n_cl = min(N_CLUSTERS, max(2, len(cands) // 10))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        labels = SpectralClustering(
            n_clusters=n_cl, affinity="precomputed", random_state=20260913, assign_labels="kmeans", n_init=3
        ).fit_predict(A)
    diag["n_clusters"] = n_cl

    # --- OU z-score within clusters ---
    resid_rets = np.log(hist[cands] / hist[cands].shift(1)).iloc[1:]
    win = resid_rets.tail(RESID_WINDOW)
    # Require full 60-day coverage (no NaN-mixing of different windows).
    full = win.notna().sum() == RESID_WINDOW
    cum = win.sum().where(full)  # 60d cumulative log-return
    long_px, short_px = {}, {}
    for cl in range(n_cl):
        members_cl = [cands[i] for i in np.where(labels == cl)[0]]
        if len(members_cl) < MIN_CLUSTER_SIZE:
            continue
        c = cum[members_cl]
        resid = c - c.mean()
        sd = resid.std(ddof=1)
        if not np.isfinite(sd) or sd <= 1e-12:
            continue
        z = resid / sd
        # OU exit persistence: keep prior holdings still dislocated.
        for t, zt in z.items():
            side = prev_pos.get(t)
            if side == 1 and zt <= -EXIT_Z:
                long_px[t] = min(long_px.get(t, 99), abs(zt))
            elif side == -1 and zt >= EXIT_Z:
                short_px[t] = min(short_px.get(t, 99), abs(zt))
        # New entries at |z| >= 2 (most extreme first, capped).
        longs = z[z <= -ENTRY_Z].sort_values().head(MAX_PER_SIDE_CLUSTER)
        shorts = z[z >= ENTRY_Z].sort_values(ascending=False).head(MAX_PER_SIDE_CLUSTER)
        for t in longs.index:
            long_px[t] = abs(z[t])
        for t in shorts.index:
            short_px[t] = abs(z[t])

    longs = sorted(long_px)
    shorts = sorted(short_px)
    # Dollar-neutral by construction: require both legs, else cash.
    if longs and shorts:
        w.loc[longs] = 0.5 / len(longs)
        w.loc[shorts] = -0.5 / len(shorts)
    diag["n_long"] = len(longs)
    diag["n_short"] = len(shorts)
    return w, diag


def build_book(closes, fund, verbose=True):
    """Monthly target-weight matrix (month-end x ticker)."""
    months = _month_ends(closes)
    fund_months = fund.index.normalize()
    # Warmup: need PRICE_WINDOW trading days + one PIT fundamental month.
    first = None
    for T in months:
        hist = closes.loc[:T]
        fm = fund_months[fund_months <= T.normalize()]
        if len(hist) >= PRICE_WINDOW and len(fm) > 0:
            first = T
            break
    if first is None:
        raise RuntimeError("no month-end satisfies warmup requirements")
    months = months[months >= first]
    if verbose:
        print(f"[spectralarb] {len(months)} rebalances, {months[0].date()} -> {months[-1].date()}")

    B_m = pd.DataFrame(0.0, index=months, columns=list(closes.columns))
    prev_pos = {}
    diags = []
    for i, T in enumerate(months):
        w, diag = _cluster_month(T, closes, fund, fund_months, prev_pos)
        B_m.loc[T] = w.values
        prev_pos = {t: (1 if v > 0 else -1) for t, v in w.items() if v != 0}
        diag["date"] = T.date().isoformat()
        diags.append(diag)
        if verbose and (i % 12 == 0 or i == len(months) - 1):
            print(
                f"  {T.date()}: cands={diag['n_candidates']} long={diag['n_long']} short={diag['n_short']}", flush=True
            )
    return B_m, pd.DataFrame(diags)


# ============================================================
# RUNNER-COMPATIBLE ALGO WRAPPER
# ============================================================
class SpectralArb(Algo):
    """Thin Algo wrapper around the monthly spectral-arb book.

    The strategy is self-contained (own PIT panels); run() ignores the
    runner's shared price frame, like SecMomAlgo. B is signal-dated
    (month-end T decision), so the runner's B.shift(1) executes at the
    next trading day's open (Convention A). The runner path charges the
    paper's 5bps/leg cost via the honest next-open engine and encodes
    its exact daily returns into X (fill-aware X, #177 pattern), so
    the runner reproduces the current run's costed equity; see
    PAPER-UNIQUE ITEMS.
    """

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "SpectralArb":
        key = mode.lower()
        if key not in SPECTRALARB_MODE_REGISTRY:
            raise ValueError(f"Unknown SpectralArb mode: {mode}")
        return SpectralArb(mode=key, **kwargs)

    def __init__(self, mode="spectralarb", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode

    def required_tickers(self):
        # Self-contained PIT-panel strategy: ignores the runner's price
        # frame. Return a benign ticker so the runner's non-empty panel
        # gate passes (the frame itself is unused).
        return ["SPY"]

    def run(self, S, n_jobs=1, log_progress=True):
        closes, _opens = _load_price_panels()
        fund = _load_fundamentals()
        B_m, _diags = build_book(closes, fund, verbose=False)
        # Honest engine: next-open execution with the paper's 5bps/leg
        # cost (gamma=GAMMA) — the same engine run_spectralarb() uses
        # for validation. The runner path previously returned plain
        # close-to-close X with no costs at all, so the runner's numbers
        # differed from the costed validation numbers.
        eq, to = execute_next_open(closes, _opens, B_m, gamma=GAMMA, initial_wealth=1.0)
        X_d = closes.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_m.reindex(X_d.index).ffill().fillna(0.0)
        # Trim leading pre-signal period (no positions yet).
        first = B_d.abs().sum(axis=1)
        first = first[first > 1e-12]
        if len(first):
            start = first.index[0]
            B_d = B_d.loc[start:]
            X_d = X_d.loc[start:]
        # Fill-aware X (#177 pattern; cf. strategy_darvas.py _run_open),
        # generalized for the dollar-neutral book. Encode the EXACT honest
        # daily return R[d] — net of the 5bps/leg cost — into X_d[d] so the
        # runner's (B.shift(1)*(X-1)) reproduces the honest equity to
        # machine precision. The book is dollar-neutral (longs +0.5 /
        # shorts -0.5) on every invested month, so sum(B) == 0 and a
        # uniform X would contribute exactly 0 to the runner's weighted
        # sum whatever its value — uniform encoding is mathematically
        # impossible here. Use the minimum-norm encoding
        # X_i = 1 + R * b_i / sum(b_j^2), which satisfies
        # sum(b_i * (X_i - 1)) == R exactly for any non-zero b.
        idx = eq.index
        X_d = X_d.loc[idx]
        B_d = B_d.loc[idx]
        honest_rets = eq.pct_change().fillna(0.0)
        B_shifted = B_d.shift(1)
        n_cash_mismatch = 0
        for day in idx:
            R = honest_rets.loc[day]
            b = B_shifted.loc[day].fillna(0.0)
            w_sum = float(b.sum())
            if abs(w_sum) > 1e-12:
                X_d.loc[day] = 1.0 + R / w_sum
            elif abs(R) > 1e-12:
                ss = float((b * b).sum())
                if ss > 1e-12:
                    # Dollar-neutral day: B-proportional encoding.
                    X_d.loc[day] = 1.0 + R * b / ss
                else:
                    # B=0 but honest return non-zero; the runner will
                    # miss it. (Rare.)
                    n_cash_mismatch += 1
        from result import AlgoResult

        res = AlgoResult(X_d, B_d, initial_wealth=1.0)
        res.mode = self.mode
        res.execution = "open"
        res.equity_net = eq
        res.daily_turnover = to
        res.n_cash_mismatch_days = n_cash_mismatch
        return res


# ============================================================
# RUN + VALIDATION
# ============================================================
def run_spectralarb(verbose=True):
    closes, opens = _load_price_panels()
    fund = _load_fundamentals()
    B_m, diags = build_book(closes, fund, verbose=verbose)
    equity, turnover = execute_next_open(closes, opens, B_m, gamma=GAMMA, initial_wealth=1.0)
    return equity, turnover, B_m, diags


def main():
    print("=" * 72)
    print("SPECTRAL CLUSTERING STAT-ARB validation (labeled reconstruction)")
    print("=" * 72)
    equity, turnover, B_m, diags = run_spectralarb(verbose=True)
    cagr, sharpe, maxdd, years = metrics(equity)
    to_ann = turnover.resample("YE").sum().mean()
    # Persist the book so follow-up analyses don't rebuild it (~12 min).
    B_m.to_parquet(os.path.join(DATA, "spectralarb_book.parquet"))
    equity.to_frame("equity").to_parquet(os.path.join(DATA, "spectralarb_equity.parquet"))
    print(f"\nWindow: {equity.index[0].date()} -> {equity.index[-1].date()} ({years:.1f}y)")
    print(f"CAGR: {cagr:.2%} | Sharpe: {sharpe:.2f} | MaxDD: {maxdd:.2%} | turnover ~{to_ann:.2f}/yr")
    print("Published (Aligrithm/Leung Sep 2026, 2000-2022, after 5bps/leg): Sharpe 0.83, +2.7%/yr excess, MaxDD -7.0%")
    rows = [
        {
            "mode": "spectralarb",
            "CAGR": cagr,
            "Sharpe": sharpe,
            "MaxDD": maxdd,
            "start": str(equity.index[0].date()),
            "end": str(equity.index[-1].date()),
            "years": years,
            "turnover_annual": to_ann,
            "published_Sharpe_after_costs": 0.83,
            "published_window": "2000-2022",
        }
    ]
    pd.DataFrame(rows).to_csv(os.path.join(DATA, "spectralarb_validation.csv"), index=False)
    diags.to_csv(os.path.join(DATA, "spectralarb_rebalance_diag.csv"), index=False)
    print("\nWrote data/spectralarb_validation.csv and data/spectralarb_rebalance_diag.csv")


if __name__ == "__main__":
    main()
