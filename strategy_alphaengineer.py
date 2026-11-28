#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Post: The Alpha Engineer (with Toby of The Intellectual Edge),
    "Multifactor Investing: 5 Factors Combined Over 15 Years" (Part 2),
    2026-10-18.
    https://thealphaengineer.substack.com/p/multifactor-investing
  - Status: RULE REPLICATION of the post's 2-factor (value+momentum) and
    3-factor (value+momentum+quality) models. The post's 5-factor version
    adds growth and size, whose exact Part-1 definitions were not
    retrievable in this sweep — NOT built (follow-up when Part 1/Part 3
    is readable).
  - What we implemented:
    Universe: S&P 500 + Nasdaq 100 + Dow 30 PIT members
    (data.investable_universe.members_on, #33), price > $3, 90-day
    average daily $ volume >= $100k.
    Every 28 days: rank every stock 0-100 (percentile) on each factor;
    composite = equal-weighted average of factor ranks (weights chosen
    a priori, per the post); split into 5 equal-count buckets; hold the
    top bucket (B5) equal-weighted. No trading costs (the source leaves
    costs out "for now").
    Factors:
      value    = EBIT yield = TTM operating income / enterprise value,
                 EV = market cap + total debt - cash (higher = better)
      momentum = 12-1 month price return (higher = better)
      quality  = gross profitability = TTM gross profit / total assets
                 (higher = better)
    Modes: ae_vm (value+momentum, 50/50), ae_vmq (+quality, thirds).
  - Our deviations:
    (a) D1 universe: Russell 3000 -> large-cap PIT panel (~1,000 names).
        The size factor cannot be tested on this universe, which is why
        only the 2- and 3-factor models are built. Expect our B5 levels
        to sit above the post's (large-cap 2015-2025 beat the average
        Russell 3000 stock); validate on the BUCKET MONOTONICITY and the
        2-factor -> 3-factor IMPROVEMENT, not the absolute 13.42/14.02%.
    (b) D2 EBIT yield = operating income / EV (Greenblatt-style; the post
        cites Greenblatt's Magic Formula as "the same idea"). If Part 1
        defines it as EBIT/market-cap, adjust on review.
    (c) D3 window: repo price panel starts 2015-01-02 -> effective start
        ~2016-03 (12-1 momentum warmup) vs the post's 2011-2025.
    (d) D4 28-day rebalance mapped to trading days; next-close execution
        via B.shift(1) (library PIT convention).
    (e) D5 PIT fundamentals via acceptedDate; TTM = sum of last 4 PIT
        quarters; balance-sheet items = latest PIT quarter.
  - Validation: post's 2011-2025 (Russell 3000, no costs): value+momentum
    B5 13.42%/yr (value 12.54%, momentum 11.88% alone); +quality B5
    14.02%/yr with bucket CAGRs 4.07 / 8.63 / 10.28 / 12.22 / 14.02;
    vs avg stock 9.97%/yr and IWV 13.32%/yr. Our numbers: see WHERE TO
    FIND RESULTS after the smoke run.

ALGORITHM INTUITION:
  No single factor beats the index (Part 1's finding), but factors make
  different mistakes: value buys traps, momentum buys about-to-turn
  names, quality buys wonderful businesses at any price. Averaging
  percentile ranks (not screening) lets a strong score on one factor
  compensate for a weaker one "up to a point" — a stock reaches the top
  bucket only by scoring well on several fronts at once. The 1+1=4
  effect: value+momentum cancel (cheap-but-falling vs expensive-but-rising
  rarely coincide), and quality separates cheap-good from cheap-bad.

WHEN IT WORKS:
  When factor premia are alive and dispersions are wide — the ranking
  sharpens at both ends as factors are added (top bucket climbs,
  bottom bucket sinks). Works when value, momentum and quality are not
  all simultaneously out of favor.

WHEN IT DOESN'T:
  Factor winters (e.g., 2018-2020 value drawdown): the composite still
  holds cheap names through multi-year underperformance. High-turnover
  28-day rebalance with no cost budget in the source — real-world costs
  eat the thin 0.70pp edge over the index the 3-factor model shows.

PAPER-UNIQUE ITEMS:
  - Percentile-rank (0-100) averaging with EQUAL a-priori weights,
    explicitly chosen before seeing results (anti-overfit discipline).
  - 5-bucket equal-weighted construction with the full bucket ladder
    reported (4.07 -> 14.02%), not just the top bucket.
  - The honest framing: "none of the five factors beat the index on its
    own" — the edge is purely combinatorial.

DRAWDOWN ANATOMY:
  - Episode: 2022 factor/market drawdown. [to be observed] Momentum
    crashes and value traps compound in fast rotations; the 28-day
    rebalance churns into the rotation.
  - Episode: 2018-2020 value winter (outside our window). [inferred]
    EBIT-yield leg drags for years while momentum/quality partially
    offset — the composite survives but the value sleeve bleeds.
  - Lesson: the 0.70pp edge over the index is pre-cost; with costs the
    3-factor top bucket is roughly index-like. [inferred from post]

WHERE TO FIND RESULTS:
  - Library file: strategy_alphaengineer.py (promoted 2026-10-18).
    (this file).
  - Data: repo panels data/{sp500,nasdaq100,dow30}_ohlcv.parquet
    (price-only) + data/membership/{sp500,nasdaq100,dow30}.csv (PIT) +
    data/fundamentals_pit_q.csv (PIT quarterly, acceptedDate).
  - Source: 2-factor B5 13.42%/yr; 3-factor B5 14.02%/yr, buckets
    4.07/8.63/10.28/12.22/14.02 (2011-2025, Russell 3000, no costs).
  - Smoke run 2026-11-10 (re-run after the market-cap fix, issue #82;
    ~2016-03 -> 2026-10-09, large-cap PIT, no costs):
      ae_vm  (2-factor B5): 11.30% CAGR / 0.66 Sharpe / -43.01% MaxDD
      ae_vmq (3-factor B5): 13.26% / 0.77 / -36.79%
      3-factor bucket ladder B1..B5: 11.86 / 9.97 / 12.37 / 12.68 / 13.26%
      single-factor B5 (same window): value 11.51%/0.66 [PRE-FIX —
        stale: value used scrambled market caps, needs re-run],
        momentum 14.66%/0.77, quality 12.88%/0.74.
    Pre-fix smoke (2026-10-18): ae_vm 11.56%/0.70/-37.18%, ae_vmq
    13.18%/0.77/-35.96%; ladder 11.54/10.42/11.56/13.16/13.18%.
    vs source 2011-2025 (Russell 3000, no costs): 2f B5 13.42%;
    3f B5 14.02%, ladder 4.07/8.63/10.28/12.22/14.02; IWV 13.32%.
    VERDICT: MIXED. What replicates: top-bucket power (B5 is the best
    bucket), factor additivity (3f beats 2f by +2.0pp — quality adds
    value, the "1+1=4" machinery works). What does NOT replicate:
    (a) the full monotonic ladder — B1-B3 are flat ~10.0-12.4% on a
    large-cap-only universe (the source's bottom-bucket spread is driven
    by small-cap junk we don't hold); (b) the headline "no factor beats
    the index alone" — in our 2016-2026 window momentum ALONE (14.66%)
    beats both composites. Likely window/universe-driven (mega-cap
    momentum 2017-2021/2023-2025; source window includes 2011/2015
    momentum drawdowns), not a logic error — but it means the composite's
    incremental value is negative in our test window. Promotion
    recommendation: WEAK unless the 5-factor version (growth+size from
    Part 1) is built and re-validated.
  - Runner, targeted trial 2026-11-10 (FILE_FILTER trial, 5 modes
    planned, 0 skipped; window 2016-02-10 -> 2026-10-09, large-cap
    PIT, no costs; runner Sharpe = CAGR/vol, CAGR annualized by
    calendar years):
      ae_vm: 11.28% CAGR / 0.59 Sharpe / -43.01% MaxDD
      ae_vmq: 13.24% / 0.72 / -36.79%
    Runner matches standalone to the second decimal on CAGR — timing
    is now identical; the small gaps are the Sharpe/CAGR conventions.
  - Fixes 2026-11-10 (issues #81, #82): (1) run() previously returned
    the pre-shifted book Be = B.shift(1), so the runner applied each
    book one trading day late (t+2 vs standalone t+1); fixed to
    return the decision-date-aligned B. (2) Market cap previously
    used liq_idx.get_indexer(use) positions into the cand-ordered
    price array, so each name after the first screened-out member
    got the wrong stock's price; fixed to each name's own close.
    The scrambled prices had flattered the value leg: ae_vm MaxDD
    deepened -37.18% -> -43.01% (standalone) and -37.42% -> -43.01%
    (runner) on the fix, and ae_vm CAGR fell 11.56% -> 11.30%.
    Pre-fix runner (Nov 1 full-library run): ae_vm 11.22%/0.62/
    -37.42%, ae_vmq 12.84%/0.71/-36.14%.
  - Paper map row: added on promotion (data/paper_algorithm_map.csv
    line 1021); updated 2026-11-10 with post-fix runner numbers.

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
from dataclasses import dataclass

import numpy as np
import pandas as pd

from algo import Algo  # noqa: F401  (imported for style parity)
from data.investable_universe import members_on
from result import AlgoResult  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = HERE

# Explicit data sources (declare-then-use): the strategy self-loads the
# large-cap OHLCV panels + PIT membership from the repo data dir and the
# PIT quarterly fundamentals file.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_ohlcv.parquet", "nasdaq100_ohlcv.parquet", "dow30_ohlcv.parquet"],
    "csv": ["membership/sp500.csv", "membership/nasdaq100.csv", "membership/dow30.csv", "fundamentals_pit_q.csv"],
}

# Per-algorithm parameters — the single place to update rules.
REBAL_DAYS = 28  # rebalance every 4 weeks (source)
PRICE_MIN = 3.0  # price > $3
ADV_MIN = 100_000  # 90-day avg daily $ volume >= $100k
MOM_SKIP = 21  # skip most recent month (trading days)
MOM_LOOKBACK = 252  # 12-month formation
N_BUCKETS = 5


def _load_prices() -> pd.DataFrame:
    """Union of S&P 500 / Nasdaq 100 / Dow 30 daily closes (repo panels)."""
    frames = []
    for name in ("sp500", "nasdaq100", "dow30"):
        df = pd.read_parquet(os.path.join(REPO_ROOT, "data", f"{name}_ohlcv.parquet"))
        px = df["Close"].sort_index()
        px = px[~px.index.duplicated(keep="first")]
        frames.append(px)
    all_px = pd.concat(frames, axis=1)
    all_px = all_px.loc[:, ~all_px.columns.duplicated(keep="first")]
    all_px = all_px[~all_px.index.duplicated(keep="first")]
    return all_px[all_px.index.dayofweek < 5].sort_index()


def _load_volumes() -> pd.DataFrame:
    frames = []
    for name in ("sp500", "nasdaq100", "dow30"):
        df = pd.read_parquet(os.path.join(REPO_ROOT, "data", f"{name}_ohlcv.parquet"))
        v = df["Volume"].sort_index()
        v = v[~v.index.duplicated(keep="first")]
        frames.append(v)
    all_v = pd.concat(frames, axis=1)
    return all_v.loc[:, ~all_v.columns.duplicated(keep="first")].sort_index()


def _pit_members(t: pd.Timestamp) -> set:
    """S&P 500 + Nasdaq 100 + Dow 30 PIT members on date t.

    Shared helper (data.investable_universe.members_on) replaces the
    local three-CSV concat + filter (#33); same spell rule (a ticker
    is a member if it was a member of ANY of the three indexes).
    """
    out = set()
    for name in ("sp500", "nasdaq100", "dow30"):
        out |= set(members_on(name, t))
    return out


def _load_fundamentals() -> pd.DataFrame:
    f = pd.read_csv(os.path.join(REPO_ROOT, "data", "fundamentals_pit_q.csv"), parse_dates=["date", "acceptedDate"])
    f = f.sort_values(["symbol", "acceptedDate"])
    return f


def _pit_ttm(f: pd.DataFrame, t: pd.Timestamp) -> pd.DataFrame:
    """Latest PIT quarter per symbol as of t + TTM sums for IS items.

    The panel stores one row per statement type; income-statement rows
    carry NaN balance-sheet fields, so pull each field family from its
    own latest PIT row.
    """
    sub = f[f["acceptedDate"] <= t].copy()
    if sub.empty:
        return sub
    sub = sub.sort_values(["symbol", "date"])
    out = pd.DataFrame(index=pd.Index(sub["symbol"].unique(), name="symbol"))
    is_rows = sub[sub["stmt"] == "income-statement"]
    if not is_rows.empty:
        g = is_rows.groupby("symbol")
        ttm = g[["grossProfit", "operatingIncome", "netIncome"]].tail(4)
        ttm = ttm.groupby(is_rows.loc[ttm.index, "symbol"]).sum()
        for c in ["grossProfit", "operatingIncome", "netIncome"]:
            out[c + "_ttm"] = ttm[c]
    bs_rows = sub[sub["stmt"] == "balance-sheet-statement"]
    if not bs_rows.empty:
        latest_bs = bs_rows.groupby("symbol").tail(1).set_index("symbol")
        for c in ["totalAssets", "totalDebt", "cashAndCashEquivalents"]:
            out[c] = latest_bs[c]
    # Shares outstanding live on the income-statement rows in this panel.
    if not is_rows.empty:
        latest_is = is_rows.groupby("symbol").tail(1).set_index("symbol")
        out["weightedAverageShsOutDil"] = latest_is["weightedAverageShsOutDil"]
    return out


# ============================================================
# ALPHA ENGINEER MODE REGISTRY
# ============================================================
AE_MODE_REGISTRY = {
    "ae_vm": {
        "label": "AlphaEngineer value (EBIT yield) + momentum 12-1 (50/50)",
        "factors": ["value", "momentum"],
        "citation": (
            "The Alpha Engineer, Part 2 (2026-10-18): 50/50 value+momentum "
            "top bucket 13.42%/yr vs 12.54% value / 11.88% momentum alone."
        ),
    },
    "ae_vmq": {
        "label": "AlphaEngineer value + momentum + quality (thirds)",
        "factors": ["value", "momentum", "quality"],
        "citation": (
            "The Alpha Engineer, Part 2 (2026-10-18): thirds top bucket "
            "14.02%/yr, buckets 4.07/8.63/10.28/12.22/14.02; IWV 13.32%."
        ),
    },
}

MODE_REGISTRY = AE_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"AlphaEngineer": ["ae_vm", "ae_vmq"]}


@dataclass
class AlphaEngineerResults:
    B: pd.DataFrame
    X: pd.DataFrame
    equity: pd.Series
    bucket_equity: dict = None  # bucket (1..5) -> equity Series (3-factor)


class AlphaEngineer(Algo):
    """The Alpha Engineer multifactor ranking (Part 2: 2- and 3-factor)."""

    # PIT stock-picker: manages its own point-in-time large-cap universe via
    # data/membership/*.csv; self-loads all data, ignores runner panel.
    PIT_MANAGED_UNIVERSE = True

    def __init__(self, factors=("value", "momentum"), mode="ae_vm", **kwargs):
        super().__init__(min_history_days=MOM_LOOKBACK + 30, **kwargs)
        self.factors = list(factors)
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "AlphaEngineer":
        key = mode if mode in AE_MODE_REGISTRY else mode.lower()
        if key not in AE_MODE_REGISTRY:
            raise ValueError(f"Unknown AlphaEngineer mode: {mode}")
        cfg = AE_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return AlphaEngineer(factors=list(cfg["factors"]), mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> AlphaEngineerResults:
        prices = _load_prices().replace(0, np.nan)
        volumes = _load_volumes()
        fund = _load_fundamentals()
        idx = prices.index
        cols = prices.columns.tolist()

        # 28-day selection dates with warmup for 12-1 momentum.
        warm = idx[MOM_LOOKBACK + MOM_SKIP + 5]
        sel_dates = []
        t = warm
        while t <= idx.max():
            tc = idx[idx <= t].max()
            if not sel_dates or tc != sel_dates[-1]:
                sel_dates.append(tc)
            t = tc + pd.Timedelta(days=REBAL_DAYS)
        sel_pos = {d: idx.get_loc(d) for d in sel_dates}

        pxv = prices.values
        dollar_vol = (prices * volumes).values

        monthly_w = pd.DataFrame(0.0, index=sel_dates, columns=cols)
        monthly_buckets = {b: pd.DataFrame(0.0, index=sel_dates, columns=cols) for b in range(1, N_BUCKETS + 1)}

        for d in sel_dates:
            j = sel_pos[d]
            members = _pit_members(d)
            cand = [c for c in cols if c in members]
            if len(cand) < 50:
                continue
            ci = np.array([cols.index(c) for c in cand])

            # Liquidity screens.
            last_px = pxv[j][ci]
            dv = dollar_vol[j - 89 : j + 1][:, ci]
            adv = np.full(dv.shape[1], -1.0)
            has = ~np.isnan(dv).all(axis=0)
            if has.any():
                adv[has] = np.nanmean(dv[:, has], axis=0)
            liquid = (last_px > PRICE_MIN) & (adv >= ADV_MIN)
            liq_cand = [cand[k] for k in range(len(cand)) if liquid[k]]
            if len(liq_cand) < 50:
                continue

            fvals = {}
            # Momentum: 12-1 month price return.
            p_now = pxv[j - MOM_SKIP][ci]
            p_then = pxv[j - MOM_SKIP - MOM_LOOKBACK][ci]
            with np.errstate(all="ignore"):
                mom = p_now / p_then - 1.0
            fvals["momentum"] = pd.Series(np.where(np.isfinite(mom), mom, np.nan), index=cand)

            # Fundamentals (PIT as of selection date).
            pit = _pit_ttm(fund, d)
            liq_idx = pd.Index(liq_cand)
            use = liq_idx[liq_idx.isin(pit.index)]
            if len(use) < 50:
                continue
            prows = pit.loc[use]
            mcap = pd.Series(last_px, index=cand).loc[use].values * prows["weightedAverageShsOutDil"].values
            with np.errstate(all="ignore"):
                ev = mcap + prows["totalDebt"].values - prows["cashAndCashEquivalents"].values
                ebit_yield = prows["operatingIncome_ttm"].values / ev
                gross_prof = prows["grossProfit_ttm"].values / prows["totalAssets"].values
            fvals["value"] = pd.Series(np.where(np.isfinite(ebit_yield), ebit_yield, np.nan), index=use)
            fvals["quality"] = pd.Series(np.where(np.isfinite(gross_prof), gross_prof, np.nan), index=use)

            # Composite rank on the intersection of available factors.
            ranks = []
            for fac in self.factors:
                s = fvals[fac].dropna()
                if len(s) < 50:
                    ranks = []
                    break
                ranks.append(s.rank(pct=True) * 100.0)
            if not ranks:
                continue
            common = ranks[0].index
            for r in ranks[1:]:
                common = common.intersection(r.index)
            if len(common) < 50:
                continue
            composite = sum(r.loc[common] for r in ranks) / len(ranks)
            try:
                buckets = pd.qcut(composite, N_BUCKETS, labels=range(1, N_BUCKETS + 1))
            except ValueError:
                continue
            top = buckets[buckets == N_BUCKETS].index.tolist()
            if not top:
                continue
            w = 1.0 / len(top)
            monthly_w.loc[d, top] = w
            for b in range(1, N_BUCKETS + 1):
                names_b = buckets[buckets == b].index.tolist()
                if names_b:
                    monthly_buckets[b].loc[d, names_b] = 1.0 / len(names_b)

        B = monthly_w.reindex(idx, method="ffill").fillna(0.0)
        first = monthly_w.abs().sum(axis=1)
        first = first[first > 1e-12]
        if not first.empty:
            B = B.loc[first.index.min() :]

        Xg = prices.pct_change(fill_method=None).add(1.0).fillna(1.0).loc[B.index]
        Be = B.shift(1).fillna(0.0)  # next-close execution, no costs (source)
        port = (Be * (Xg - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()

        bucket_equity = {}
        if self.factors == ["value", "momentum", "quality"]:
            for b in range(1, N_BUCKETS + 1):
                Bb = monthly_buckets[b].reindex(idx, method="ffill").fillna(0.0)
                if not first.empty:
                    Bb = Bb.loc[first.index.min() :]
                be = Bb.shift(1).fillna(0.0)
                pb = (be * (Xg - 1.0)).sum(axis=1)
                bucket_equity[b] = (1.0 + pb.fillna(0.0)).cumprod()
        return AlphaEngineerResults(B=B, X=Xg, equity=equity, bucket_equity=bucket_equity)


__all__ = ["AlphaEngineer", "AE_MODE_REGISTRY", "AlphaEngineerResults", "MODE_REGISTRY"]

# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        cagr = float(eq.iloc[-1] ** (252.0 / n) - 1.0)
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, maxdd

    print(
        "Source (2011-2025, Russell 3000, no costs): 2-factor B5 13.42%/yr; "
        "3-factor B5 14.02%/yr, buckets 4.07/8.63/10.28/12.22/14.02; "
        "IWV 13.32%"
    )
    print(
        "Ours: ~2016->2026-10, large-cap PIT panel (expect higher levels; validate monotonicity + 2f->3f improvement)"
    )
    for _smoke_mode in AE_MODE_REGISTRY:
        _smoke_algo = AlphaEngineer.from_registry(_smoke_mode)
        _res = _smoke_algo.run()
        _c, _s, _d = _stats(_res.equity)
        print(f"{_smoke_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} (n={len(_res.equity)})")
        if _res.bucket_equity:
            _ladder = []
            for _b in range(1, N_BUCKETS + 1):
                _bc, _, _ = _stats(_res.bucket_equity[_b])
                _ladder.append(f"B{_b}={_bc:.2%}")
            print(f"  3-factor bucket ladder: {' '.join(_ladder)} (source: 4.07/8.63/10.28/12.22/14.02)")
