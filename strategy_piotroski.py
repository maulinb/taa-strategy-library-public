#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PIOTROSKI + MOMENTUM 3x2 STOCK-SELECTION SLEEVE.
================================================
Combines Piotroski (2000) F-score value/quality ranking with 12-1
cross-sectional momentum in an independent 3x2 double sort:

    F-score tiers:  weak 0-3 | mid 4-6 | strong 7-9
    Momentum:       high (>= median) | low (< median)

Six sleeves (one per cell), each top-20 equal-weight, monthly rebalance,
next-open execution, 2bps costs, point-in-time S&P 500 membership.

SURVIVORSHIP BIAS WARNING (Oct 10, 2026):
  Membership is point-in-time (data/investable_universe.py), but the price
  panel (data/sp500_ohlcv.parquet) only covers 672 of 1177 ever-members.
  Removed/delisted tickers are mostly missing from FMP history, so the
  backtest cannot trade the full historical roster. Measured impact on this
  file's family (strategy_stockpick_pit.py, Oct 2026): momentum-only
  24.26% CAGR on current constituents -> 13.74% on ever-members (-10.5pp);
  Piotroski+momentum 18.03% -> 12.72% (-5.3pp). Treat CAGRs below as UPPER
  BOUNDS. See also "PAPER-UNIQUE ITEMS / coverage".

SOURCE:
  - Paper: Piotroski, J.D. (2000), "Value Investing: The Use of Historical
    Financial Statement Information to Separate Winners from Losers",
    Journal of Accounting Research 38 (Supplement): 1-41.
    Momentum leg: Jegadeesh & Titman (1993, JF) 12-1 cross-sectional.
    Interaction: Piotroski & So (2012, JAE) show F-score complements
    momentum/value signals rather than subsuming them.
  - Status: labeled reconstruction (original research assembly of published
    components). The 3x2 grid, monthly cadence, and TTM-quarterly F-score
    are OUR SPEC, not the papers'.
  - What we implemented: 9 Piotroski signals on TTM quarterly financials
    (see PAPER-UNIQUE ITEMS for the quarterly adaptations); independent
    3x2 sort on F-tier x 12-1 momentum; top-20 equal-weight per sleeve;
    monthly rebalance; trade at next open; 2bps half-turnover cost.
  - Deviations from Piotroski (2000):
      * Annual -> TTM-quarterly (needs 8 quarters history, not 2 years).
      * Leverage uses totalDebt/totalAssets (quarterly file has no
        longTermDebt field).
      * Share issuance compares quarterly weighted-average diluted shares
        vs 4 quarters ago with 1% tolerance (annual-share-count spirit).
      * Universe is S&P 500 (large-cap), not Piotroski's high book-to-market
        quintile. Expect a smaller value premium: within large caps the
        F-score is a quality/profitability tilt, not deep value.
  - Validation: 2026-10-10, PIT S&P 500, Feb 2016 -> Oct 2026 (10.69y),
    monthly rebalance, next-open execution, 2bps half-turnover cost:
      piotroski_mom_3x2  16.04% CAGR / 0.87 Sharpe / -38.44% MaxDD / 4.5x TO
      piotroski_strong_mom 17.23% / 0.78 / -37.76% / 4.1x
      piotroski_only      11.25% / 0.65 / -38.22% / 3.4x
      mom_only (12-1)    16.56% / 0.70 / -38.48% / 4.1x
      sp500_equalweight   10.88% / 0.66 / -39.69% / 0.4x
      SPY buy-hold (ref)  12.01% / 0.75 / -34.10%
    Per-cell: strong_hi 17.23%/0.78, strong_lo 9.34%/0.57, mid_hi 15.21%,
      mid_lo 14.97%/0.86, weak_hi 13.11%/0.60, weak_lo 22.24%/0.86 on ~7
      names with -45.03% MaxDD (distressed-rebound concentration, not a
      standalone sleeve). CAGRs are UPPER BOUNDS (survivorship caveat above).
      See WHERE TO FIND RESULTS.
    Per-mode annotations (2026-10-18, at Maulin's direction: keep all four
    modes, differences labeled):
      piotroski_mom_3x2  - diagnostic grid (3x2 F-score x momentum interaction
        test). Trails mom_only (16.04% vs 16.56%) because the weak-F cells
        drag; keep as research reference, not a recommended sleeve.
      piotroski_strong_mom - the actionable sleeve: the only mode beating
        plain momentum (+0.7pp CAGR / +0.08 Sharpe). The F-score's marginal
        value lives here; 17.23% still beats SPY by ~5pp in absolute terms.
      piotroski_only - pure paper replication in the wrong universe (S&P 500
        large-cap vs Piotroski's high book-to-market quintile). Trails SPY
        (11.25% vs 12.01%); keep as paper-match reference showing the paper's
        value premium does not transfer to large caps.
      mom_only (12-1) - the benchmark the F-score was tested against, not a
        Piotroski claim; kept so the +0.7pp marginal contribution stays
        visible.
    Re-measured 2026-11-15 (#41/#43, same window/panels, next-open, 2bps):
      mom_3x2 16.95%/0.90/-38.71%, strong_mom 18.11%/0.80/-37.76%,
      only 10.37%/0.61/-38.31%, mom_only 18.04%/0.73/-38.48%.
      Drift vs Oct 10 is a data-vintage/baseline anomaly (baseline panels
      irreproducible - the Oct 16 snapshot is gone); no logic change.

ALGORITHM INTUITION:
  F-score separates financially strong firms (profitable, liquid,
  deleveraging, improving margins) from weak ones; momentum rides
  relative-strength persistence. The interaction bet: strong-fundamentals
  winners keep winning (earnings support the trend), while weak-
  fundamentals losers keep losing. The 3x2 grid isolates whether the
  F-score adds anything beyond momentum alone (strong/hi vs weak/hi)
  and whether momentum adds anything beyond quality (strong/hi vs
  strong/lo).

WHEN IT WORKS:
  Dispersed, trending markets where fundamentals and price trend agree
  (e.g., 2016-2021 quality-momentum regime). The strong/hi cell should
  shine when earnings growth is rewarded and trends persist.

WHEN IT DOESN'T:
  Sharp reversals (momentum crash: the hi-momentum cells hold stale
  winners into the drawdown); value rallies led by weak-F names
  (deep-value rebounds the F-score explicitly avoids); earnings-driven
  whipsaws where quarterly TTM signals flip faster than prices.

PAPER-UNIQUE ITEMS:
  - PIT discipline: F-score at month-end T uses only statement rows with
    acceptedDate <= T (data/fundamentals_pit_q.csv). Median reporting lag
    is 34 days, so no 3-month blanket lag is needed; exact dates are used.
    Minor caveat: restated filings resolve to the latest acceptedDate
    globally (keep='last' per quarter), so a restatement published after T
    is visible at T. Restatements are rare (<1% of rows); directional only.
  - 12-1 momentum: close(T-1m)/close(T-12m) - 1, Jegadeesh-Titman skip.
  - Within-cell selection: hi-momentum cells rank by momentum; lo-momentum
    cells rank by F-score (tie-break: momentum). Top 20, equal-weight.
    Grid mode = 1/6 capital per cell (cells are disjoint by construction).
  - Forced discipline: candidates are PIT members only; a removed holding
    is ineligible at the next rebalance (sold then, marked at last price).
    A delisted holding with no price is frozen at its last valid relative
    (=1.0) until the next rebalance liquidates it.
  - Coverage: F-score requires 8 quarters of statements; momentum requires
    13 month-ends of prices. Backtest starts Feb 2016 (price panel starts
    2015-01-02). Average candidate coverage is reported in validation.
  - Turnover: monthly stock rotation. Reported explicitly per mode; expect
    materially higher turnover than monthly TAA (the standing caveat).

DRAWDOWN ANATOMY:
  (From Oct 10, 2026 validation; episode decomposition not yet run.)
  - All four modes share a ~-38% MaxDD (vs SPY -34.1%, EW -39.7%),
    indicating the worst episode is market-driven (COVID crash and/or
    2022 bear) rather than sleeve-specific. The quality tilt did not
    cushion the drawdown vs pure momentum here.
  - weak_lo cell (-45.03%) and weak_hi (-48.78%) draw down deeper: thin
    (~5-7 name) distressed sleeves concentrate crash risk; their high
    CAGR is rebound compensation, not free alpha.
  - Mechanism (inferred): monthly top-20 momentum holds pre-crash winners
    into V-reversals; F-score refreshes quarterly-TTM, slower than prices.
  - Observed vs inferred: MaxDD depths observed; episode dates and the
    rebound path are inferred — needs review via holdings-level
    decomposition.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "strategy_piotroski.py")
  - Strategy-specific: data/piotroski_validation_20261010.csv (modes),
    data/piotroski_grid_cells_20261010.csv (per-cell sleeves)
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
import warnings

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

_HERE = os.path.dirname(os.path.abspath(__file__))
# Repo data dir (Oct 17, 2026): this file lives at root when promoted, or in
# research/sandbox/ while quarantined — the Oct 16 quarantine move broke the
# relative "data" assumption, so fresh clones crashed with FileNotFoundError.
if os.path.exists(os.path.join(_HERE, "data", "ensure_cache.py")):
    _DATA_DIR = os.path.join(_HERE, "data")
else:
    _DATA_DIR = os.path.normpath(os.path.join(_HERE, "..", "..", "data"))
sys.path.insert(0, _DATA_DIR)
from investable_universe import members_on  # noqa: E402

from data.ensure_cache import ensure_cache  # noqa: E402
from taa_common.signals import _num

HERE = _HERE
DATA = _DATA_DIR
OHLCV = os.path.join(DATA, "sp500_ohlcv.parquet")
FUND_PIT_Q = os.path.join(DATA, "fundamentals_pit_q.csv")
FSCORE_CACHE = os.path.join(DATA, "piotroski_fscores_pit.parquet")

GAMMA = 0.0002  # 2bps half-turnover cost (Maulin's standing realistic cost)
TOP_N = 20  # names per sleeve
F_TIERS = [("weak", 0, 3), ("mid", 4, 6), ("strong", 7, 9)]
CELLS = [(t, m) for t, _, _ in F_TIERS for m in ("hi", "lo")]

# Explicit data sources (declare-then-use). PIT_MANAGED_UNIVERSE strategies
# manage their own panel, but the declaration documents the dependencies:
# price history + PIT fundamentals feed the F-score builder; the F-score
# cache is built by this module via ensure_cache on first run.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_ohlcv.parquet", "piotroski_fscores_pit.parquet", "spy_daily.parquet"],
    "csv": ["fundamentals_pit_q.csv"],
}

MODE_PARAMS = {
    # The full 3x2 grid: 1/6 capital per cell, each cell top-20 EW.
    "piotroski_mom_3x2": {"sleeve": "grid"},
    # Concentrated interaction bet: strong-F (7-9) + high momentum only.
    "piotroski_strong_mom": {"sleeve": "strong_hi"},
    # Controls: F-score alone / momentum alone.
    "piotroski_only": {"sleeve": "f_only"},
    "mom_only": {"sleeve": "mom_only"},
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


# ============================================================
# DATA
# ============================================================
def load_ohlcv():
    """Closes and opens DataFrames (date x ticker) from the OHLCV panel."""
    px = pd.read_parquet(ensure_cache("sp500_ohlcv.parquet")).sort_index()
    closes = px["Close"].astype(float)
    opens = px["Open"].astype(float)
    return closes, opens


def compute_pit_fscore_panel(force=False):
    """Monthly PIT F-score panel (month-end x ticker), cached to parquet.

    For each ticker and each fiscal quarter q with all three statements
    present, compute the 9 Piotroski signals on TTM(q) vs TTM(q-4).
    The score for quarter q becomes known at avail[q] = max acceptedDate
    over the 8 quarters of inputs. Month-end T sees the latest quarter
    with avail <= T (merge_asof). No lookahead: only acceptedDate <= T
    rows ever enter the computation.
    """
    if not force and os.path.exists(FSCORE_CACHE):
        return pd.read_parquet(ensure_cache("piotroski_fscores_pit.parquet"))

    df = pd.read_csv(FUND_PIT_Q, parse_dates=["date", "acceptedDate"])
    df["q"] = df["date"].dt.normalize()
    closes, _ = load_ohlcv()
    months = closes[closes.notna().any(axis=1)].resample("ME").last().index
    # Oct 17, 2026: normalize explicitly — resample may yield non-nano
    # resolution on newer pandas; merge_asof needs [ns] like q_avail.
    months = months.astype("datetime64[ns]")
    months = months[months >= "2015-01-31"]

    out = {}
    n_sym = 0
    for sym, g in df.groupby("symbol"):
        frames = {}
        try:
            for stmt in ("income-statement", "balance-sheet-statement", "cash-flow-statement"):
                s = (
                    g[g["stmt"] == stmt]
                    .sort_values("acceptedDate")
                    .drop_duplicates("q", keep="last")
                    .set_index("q")
                    .sort_index()
                )
                frames[stmt] = s
        except Exception as e:
            print(f"  [piotroski] statement processing failed for {sym} ({e}); skipping symbol")
            continue
        idx = frames["income-statement"].index
        for stmt in ("balance-sheet-statement", "cash-flow-statement"):
            idx = idx.intersection(frames[stmt].index)
        idx = idx.sort_values()
        if len(idx) < 8:
            continue
        inc = frames["income-statement"].reindex(idx)
        bal = frames["balance-sheet-statement"].reindex(idx)
        cf = frames["cash-flow-statement"].reindex(idx)

        rev = _num(inc["revenue"]).values
        gp_ = _num(inc["grossProfit"]).values
        ni = _num(inc["netIncome"]).values
        sh = _num(inc["weightedAverageShsOutDil"]).values
        cfo = _num(cf["operatingCashFlow"]).values
        ta = _num(bal["totalAssets"]).values
        ca = _num(bal["totalCurrentAssets"]).values
        cl = _num(bal["totalCurrentLiabilities"]).values
        debt = _num(bal["totalDebt"]).values
        avail = np.maximum.reduce(
            [
                inc["acceptedDate"].values.astype("datetime64[ns]"),
                bal["acceptedDate"].values.astype("datetime64[ns]"),
                cf["acceptedDate"].values.astype("datetime64[ns]"),
            ]
        )

        Q = len(idx)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")

            def ttm4(x):
                x = np.asarray(x, dtype=float)
                c = np.cumsum(np.where(np.isnan(x), 0.0, x))
                c4 = np.concatenate([np.zeros(4), c[:-4]])
                return c - c4

            ttm_rev, ttm_gp, ttm_ni, ttm_cfo = (ttm4(rev), ttm4(gp_), ttm4(ni), ttm4(cfo))
            req = np.column_stack([rev, gp_, ni, sh, cfo, ta, ca, cl, debt])
            valid_q = (~np.isnan(req).any(axis=1)) & (ta > 0) & (cl > 0)
            # TTM needs 4 consecutive valid quarters
            ttm_ok = pd.Series(valid_q.astype(float)).rolling(4).min().values == 1.0

            score = np.full(Q, np.nan)
            q_avail = np.full(Q, np.datetime64("NaT", "ns"))
            for i in range(7, Q):
                if not (ttm_ok[i] and ttm_ok[i - 4]):
                    continue
                j = i - 4
                if not (ttm_rev[i] > 0 and ttm_rev[j] > 0):
                    continue
                roa, roa_p = ttm_ni[i] / ta[i], ttm_ni[j] / ta[j]
                lev, lev_p = debt[i] / ta[i], debt[j] / ta[j]
                cr, cr_p = ca[i] / cl[i], ca[j] / cl[j]
                gm, gm_p = ttm_gp[i] / ttm_rev[i], ttm_gp[j] / ttm_rev[j]
                at, at_p = ttm_rev[i] / ta[i], ttm_rev[j] / ta[j]
                if not np.isfinite([roa, roa_p, lev, lev_p, cr, cr_p, gm, gm_p, at, at_p]).all():
                    continue
                s = 0.0
                s += roa > 0  # F_ROA
                s += ttm_cfo[i] > 0  # F_CFO
                s += roa > roa_p  # F_DROA
                s += ttm_cfo[i] > ttm_ni[i]  # F_ACCRUAL
                s += lev < lev_p  # F_DLEVER
                s += cr > cr_p  # F_DLIQUID
                s += sh[i] <= sh[j] * 1.01  # F_EQOFFER (1% tolerance)
                s += gm > gm_p  # F_DMARGIN
                s += at > at_p  # F_DTURN
                score[i] = s
                q_avail[i] = np.max(avail[i - 7 : i + 1])

        m = ~np.isnan(score) & ~np.isnat(q_avail)
        if m.sum() == 0:
            continue
        qm = pd.DataFrame({"avail": q_avail[m], "score": score[m]})
        qm = qm.sort_values("avail")
        ms = pd.DataFrame({"T": months})
        mg = pd.merge_asof(ms.sort_values("T"), qm, left_on="T", right_on="avail", direction="backward")
        out[sym] = mg.set_index("T")["score"].values
        n_sym += 1

    panel = pd.DataFrame(out, index=months).sort_index(axis=1)
    panel.to_parquet(FSCORE_CACHE)
    return panel


# ============================================================
# STRATEGY
# ============================================================
class PiotroskiMomentum(Algo):
    """Piotroski F-score x 12-1 momentum 3x2 sleeve. Monthly, next-open."""

    PIT_MANAGED_UNIVERSE = True  # #25 follow-up: loads own panel; runner supplies minimal frame

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "PiotroskiMomentum":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown piotroski mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        return PiotroskiMomentum(mode=key, **cfg, **kwargs)

    def __init__(self, mode="piotroski_mom_3x2", sleeve="grid", gamma=GAMMA, top_n=TOP_N, cell=None, **kwargs):
        super().__init__(min_history_months=14, **kwargs)
        self.mode = mode
        self.sleeve = sleeve
        self.gamma = float(gamma)
        self.top_n = int(top_n)
        self.cell = cell  # for per-cell diagnostics: (tier, mom) or None
        self._picks = {}
        self._coverage = {}
        self._last_result = None

    # --------------------------------------------------------
    def _tier_of(self, f):
        if f <= 3:
            return "weak"
        if f <= 6:
            return "mid"
        return "strong"

    def _monthly_weights(self, closes_m, fscore_m):
        months = closes_m.index
        tickers = list(closes_m.columns)
        mom = closes_m.shift(1) / closes_m.shift(12) - 1.0  # 12-1
        B = pd.DataFrame(0.0, index=months, columns=tickers)

        for T in months[12:]:
            tstr = T.date().isoformat()
            members = [t for t in members_on("sp500", tstr) if t in closes_m.columns]
            if not members:
                continue
            mrow = mom.loc[T, members].dropna()
            n_members = len(members)
            n_mom = len(mrow)
            if self.sleeve in ("grid", "strong_hi", "f_only"):
                fm = [t for t in members if t in fscore_m.columns]
                frow = fscore_m.loc[T, fm].dropna() if (fm and T in fscore_m.index) else pd.Series(dtype=float)
                cand = mrow.index.intersection(frow.index)
                f = frow.loc[cand]
                m = mrow.loc[cand]
                n_f = len(cand)
            else:
                cand, f, m = mrow.index, None, mrow
                n_f = 0
            self._coverage[T] = (n_members, n_mom, n_f)
            if len(cand) == 0:
                continue  # cash

            picks_w = {}
            if self.sleeve == "mom_only":
                picks = m.sort_values(ascending=False).head(self.top_n).index
                for t in picks:
                    picks_w[t] = 1.0 / len(picks)
            elif self.sleeve == "f_only":
                strong = f[f >= 7]
                if len(strong):
                    order = (
                        pd.DataFrame({"f": strong})
                        .join(m.rename("m"), how="left")
                        .sort_values(["f", "m"], ascending=[False, False])
                    )
                    picks = order.head(self.top_n).index
                    for t in picks:
                        picks_w[t] = 1.0 / len(picks)
            else:
                med = m.median()
                tiers = {"weak": f[f <= 3], "mid": f[(f > 3) & (f <= 6)], "strong": f[f >= 7]}
                cell_ps = {}
                for tname, tpool in tiers.items():
                    for mname in ("hi", "lo"):
                        pool = (
                            tpool[m.loc[tpool.index] >= med].index
                            if mname == "hi"
                            else tpool[m.loc[tpool.index] < med].index
                        )
                        if len(pool) == 0:
                            cell_ps[(tname, mname)] = []
                            continue
                        if mname == "hi":
                            picks = m.loc[pool].sort_values(ascending=False).head(self.top_n).index.tolist()
                        else:
                            odf = (
                                pd.DataFrame({"f": f.loc[pool]})
                                .join(m.rename("m"), how="left")
                                .sort_values(["f", "m"], ascending=[False, False])
                            )
                            picks = odf.head(self.top_n).index.tolist()
                        cell_ps[(tname, mname)] = picks
                if self.sleeve == "strong_hi":
                    picks = cell_ps[("strong", "hi")]
                    for t in picks:
                        picks_w[t] = 1.0 / len(picks) if picks else 0.0
                else:  # grid: 1/6 capital per cell
                    for cell_id, picks in cell_ps.items():
                        if self.cell is not None and cell_id != self.cell:
                            continue
                        w = (1.0 / 6.0) / len(picks) if picks else 0.0
                        for t in picks:
                            picks_w[t] = picks_w.get(t, 0.0) + w
            if picks_w:
                self._picks[T] = list(picks_w.keys())
                for t, w in picks_w.items():
                    B.loc[T, t] = w
        return B

    # --------------------------------------------------------
    def _run_open(self, closes, opens, B_m, initial_wealth=1.0):
        """Monthly decisions, honest next-open execution.

        Signal at month-end T; old portfolio earns close_T -> open_{T+1};
        trade at open_{T+1} paying gamma * half-turnover; new portfolio
        earns open -> close daily until the next rebalance.
        """
        tickers = list(closes.columns)
        n = len(tickers)
        idx = closes.index
        trade_map = {}
        for T, w in B_m.iterrows():
            pos = idx.searchsorted(T, side="right")
            if pos < len(idx):
                trade_map[idx[pos]] = w.values.astype(float)

        P = closes.values
        O = opens.values
        n_days = len(idx)
        b_hat = np.zeros(n)
        wealth = np.full(n_days, initial_wealth)
        turnover = np.zeros(n_days)
        W = initial_wealth
        for d in range(1, n_days):
            o_rel = np.where(np.isfinite(O[d] / P[d - 1]), O[d] / P[d - 1], 1.0)
            c_rel = np.where(np.isfinite(P[d] / O[d]), P[d] / O[d], 1.0)
            W *= float(b_hat @ o_rel) + (1.0 - b_hat.sum())  # overnight
            day = idx[d]
            if day in trade_map:
                bo = b_hat * o_rel
                s = bo.sum()
                b_open = bo / s if s > 0 else np.zeros(n)
                w = trade_map[day].copy()
                w[~(np.isfinite(O[d]) & np.isfinite(P[d]))] = 0.0
                s = w.sum()
                w = w / s if s > 0 else np.zeros(n)
                to = np.abs(w - b_open).sum() / 2.0
                turnover[d] = to
                W *= 1.0 - self.gamma * to
                b_hat = w
            W *= float(b_hat @ c_rel) + (1.0 - b_hat.sum())  # intraday
            bc = b_hat * c_rel
            s = bc.sum()
            b_hat = bc / s if s > 0 else np.zeros(n)
            wealth[d] = W

        # trim leading pre-signal period (no non-zero allocation yet);
        # deliberate mid-stream liquidations to cash still execute.
        wsum = {d: trade_map[d].sum() for d in trade_map}
        traded = np.array([(idx[d] in wsum and wsum[idx[d]] > 0) for d in range(n_days)])
        first = int(np.argmax(traded)) if traded.any() else 0
        eq = pd.Series(wealth, index=idx).iloc[first:]
        to_s = pd.Series(turnover, index=idx).iloc[first:]

        X_d = closes.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_m.reindex(idx, method="ffill").fillna(0.0)
        res = AlgoResult(X_d.loc[eq.index], B_d.loc[eq.index], initial_wealth=initial_wealth)
        res.mode = self.mode
        res.execution = "open"
        res.equity_net = eq / eq.iloc[0] * initial_wealth
        res.daily_turnover = to_s
        return res

    # --------------------------------------------------------
    def run(self, S=None, n_jobs=1, log_progress=True):
        closes, opens = load_ohlcv()
        fscore_m = compute_pit_fscore_panel()
        closes_m = closes[closes.notna().any(axis=1)].resample("ME").last()
        fscore_m = fscore_m.reindex(closes_m.index)
        B_m = self._monthly_weights(closes_m, fscore_m)
        res = self._run_open(closes, opens, B_m)
        self._last_result = res
        return res


MODE_REGISTRY = {k: PiotroskiMomentum for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"PiotroskiMomentum": ["piotroski_mom_3x2", "piotroski_strong_mom", "piotroski_only", "mom_only"]}

# Per-algorithm ticker roles — the single place to update tickers
# for piotroski. Algo logic reads tickers from here; never
# hardcode ticker literals in logic. Role names are strategy-specific.
_TICKERS = {
    "equity": "SPY",  # asset-class default
}


# ============================================================
# VALIDATION
# ============================================================
from taa_common.metrics import _metrics


def _ew_benchmark(closes, opens):
    """Monthly-rebalanced equal-weight PIT S&P 500, same engine/costs."""
    closes_m = closes[closes.notna().any(axis=1)].resample("ME").last()
    months = closes_m.index
    tickers = list(closes.columns)
    B = pd.DataFrame(0.0, index=months, columns=tickers)
    for T in months[12:]:
        members = [t for t in members_on("sp500", T.date().isoformat()) if t in closes.columns]
        px_ok = closes_m.loc[T, members].notna()
        el = [t for t in members if px_ok[t]]
        if el:
            B.loc[T, el] = 1.0 / len(el)
    strat = PiotroskiMomentum(mode="mom_only", sleeve="mom_only")
    return strat._run_open(closes, opens, B)


def main():
    print("building PIT F-score panel (cached after first run)...")
    fscore_m = compute_pit_fscore_panel()
    closes, opens = load_ohlcv()
    print(f"F panel: {fscore_m.shape}, closes: {closes.shape}")

    rows = []
    # --- mode runs ---
    for mode in MODE_PARAMS:
        a = PiotroskiMomentum.from_registry(mode)
        res = a.run()
        eq = res.equity_net
        cagr, sharpe, maxdd, years = _metrics(eq)
        to_yr = res.daily_turnover.sum() / years
        cov = list(a._coverage.values())
        rows.append(
            {
                "mode": mode,
                "CAGR": round(cagr, 4),
                "Sharpe": round(sharpe, 4),
                "MaxDD": round(maxdd, 4),
                "turnover_yr": round(to_yr, 2),
                "years": round(years, 2),
                "avg_members": round(float(np.mean([c[0] for c in cov])), 1),
                "avg_mom_cand": round(float(np.mean([c[1] for c in cov])), 1),
                "avg_F_cand": round(float(np.mean([c[2] for c in cov])), 1),
            }
        )
        print(f"{mode:22s} CAGR {cagr:7.2%}  Sharpe {sharpe:5.2f}  MaxDD {maxdd:7.2%}  TO/yr {to_yr:6.1f}x")

    # --- per-cell sleeves ---
    closes_m = closes[closes.notna().any(axis=1)].resample("ME").last()
    fsc = fscore_m.reindex(closes_m.index)
    cell_rows = []
    for cell_id in CELLS:
        a = PiotroskiMomentum(mode="piotroski_mom_3x2", sleeve="grid", cell=cell_id)
        B_m = a._monthly_weights(closes_m, fsc)
        avg_names = float((B_m > 0).sum(axis=1).mean())
        # cell sleeve gets FULL capital (not 1/6) for standalone reporting
        B_m = B_m * 6.0
        res = a._run_open(closes, opens, B_m)
        eq = res.equity_net
        cagr, sharpe, maxdd, years = _metrics(eq)
        to_yr = res.daily_turnover.sum() / years
        cell_rows.append(
            {
                "cell": f"{cell_id[0]}_{cell_id[1]}",
                "CAGR": round(cagr, 4),
                "Sharpe": round(sharpe, 4),
                "MaxDD": round(maxdd, 4),
                "turnover_yr": round(to_yr, 2),
                "avg_names": round(avg_names, 1),
            }
        )
        print(
            f"cell {cell_id[0]:6s}_{cell_id[1]}  CAGR {cagr:7.2%}  "
            f"Sharpe {sharpe:5.2f}  MaxDD {maxdd:7.2%}  TO/yr {to_yr:6.1f}x  "
            f"names {avg_names:5.1f}"
        )

    # --- EW benchmark ---
    res = _ew_benchmark(closes, opens)
    cagr, sharpe, maxdd, years = _metrics(res.equity_net)
    to_yr = res.daily_turnover.sum() / years
    rows.append(
        {
            "mode": "sp500_equalweight",
            "CAGR": round(cagr, 4),
            "Sharpe": round(sharpe, 4),
            "MaxDD": round(maxdd, 4),
            "turnover_yr": round(to_yr, 2),
            "years": round(years, 2),
            "avg_members": "",
            "avg_mom_cand": "",
            "avg_F_cand": "",
        }
    )
    print(f"{'sp500_equalweight':22s} CAGR {cagr:7.2%}  Sharpe {sharpe:5.2f}  MaxDD {maxdd:7.2%}  TO/yr {to_yr:6.1f}x")

    # --- SPY buy-and-hold reference ---
    try:
        spy = pd.read_parquet(ensure_cache("spy_daily.parquet"))
        scol = _TICKERS["equity"] if _TICKERS["equity"] in spy.columns else spy.columns[0]
        spx = spy[scol].dropna().astype(float)
        eq0 = spx / spx.iloc[0]
        cagr, sharpe, maxdd, years = _metrics(eq0)
        rows.append(
            {
                "mode": "spy_buyhold",
                "CAGR": round(cagr, 4),
                "Sharpe": round(sharpe, 4),
                "MaxDD": round(maxdd, 4),
                "turnover_yr": 0.0,
                "years": round(years, 2),
                "avg_members": "",
                "avg_mom_cand": "",
                "avg_F_cand": "",
            }
        )
        print(f"{'spy_buyhold':22s} CAGR {cagr:7.2%}  Sharpe {sharpe:5.2f}  MaxDD {maxdd:7.2%}")
    except Exception as e:
        print("SPY ref skipped:", e)

    pd.DataFrame(rows).to_csv(os.path.join(DATA, "piotroski_validation_20261010.csv"), index=False)
    pd.DataFrame(cell_rows).to_csv(os.path.join(DATA, "piotroski_grid_cells_20261010.csv"), index=False)
    print("wrote data/piotroski_validation_20261010.csv + data/piotroski_grid_cells_20261010.csv")


if __name__ == "__main__":
    main()
