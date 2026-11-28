#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Morningstar Target Momentum WAFFR — quarterly top-100 equal-weight momentum
with fundamental quality overlay (labeled reconstruction).

SOURCE:
  - Paper/site: Morningstar, "Morningstar Target Value and Momentum
    Indexes" (May 2022, Alex Bryan) — the Target Momentum construction:
    https://assets.contentstack.io/v3/assets/bltabf2a7413d5a8f05/blta8cbf0bccf2fbea3/62e943aa022e5e700e65c9b6/Morningstar-Target-Value-and-Momentum-Indexes.pdf
    plus the live construction summary (indexes.morningstar.com,
    (c) 2025): "Morningstar Target Momentum Indexes".
  - Replication status: LABELED RECONSTRUCTION (do-not-attribute).
  - What we implemented: each quarter-end, every PIT S&P 500 member gets a
    Weighted Average Fundamental Factor Rank (WAFFR) over the paper's six
    metrics — (1) % change in price from 12-month high, (2) price change
    from month-end 9 months ago, (3) price change from month-end 3 months
    ago, (4) 3-month fiscal EPS estimate revision, (5) latest fiscal period
    earnings surprise, (6) trailing return on equity. Each metric is ranked
    0-100 across eligible stocks (higher = better); WAFFR is the weighted
    mean. Top 100 by WAFFR are held equal-weight, reconstituted quarterly,
    with an incumbency buffer and a sector-concentration cap.
  - Validation: the paper reports index-level wealth/relative charts and
    factor regressions, not a single replicable CAGR/Sharpe/MaxDD for an
    S&P 500 implementation — no published headline to validate against.
    See data/waffr_validation.csv for our measured stats.
  - VINTAGE CAVEAT: the six factors are confirmed in the May 2022 paper
    and the 2025 construction summary, but neither publishes the factor
    WEIGHTS. We use the weights from the older "Construction Rules for the
    Morningstar Canada Target Momentum Index" (Oct 2014): trailing ROE
    20%, 3-month fiscal EPS estimate revision 30%, latest quarterly
    earnings surprise 10%, price change from month-end 3 months ago 10%,
    price change from month-end 9 months ago 10%, % change in price from
    12-month high 20%. Weights may have changed since 2014.
  - Our deviations:
    D1. Universe: PIT S&P 500 (repo's equity universe) instead of the
        Morningstar US Market index (top 97% of investable US market).
    D2. "3-month fiscal EPS estimate revision": no I/B/E/S-style fiscal EPS
        estimate history in the repo. PROXY: rev_3m from
        data/earnrev_revision.parquet (FMP analyst recommendation-grade
        revisions — direction/breadth of analyst capitulation, the same
        proxy strategy_earnrev.py uses). Available from 2011-12; before
        that the factor is dropped and weights renormalize.
    D3. "Latest fiscal period earnings surprise": no analyst-surprise data.
        PROXY: time-series SUE from data/pead_sue.parquet (seasonal
        random-walk surprise, Bernard & Thomas style, as computed by
        strategy_pead.py).
    D4. "Trailing return on equity": ni_ttm / equity from the PIT TTM
        fundamentals panel (data/fundamentals_ttm_pit.parquet, PIT-safe);
        available from 2016-01 — before that the factor drops out and
        weights renormalize.
    D5. Liquidity/market-cap screens: the paper applies them; S&P 500 PIT
        membership is itself a large-cap liquidity screen, so no extra
        screen is applied.
    D6. Sector constraint: the paper constrains sector weights (tolerance
        unpublished). We cap at 30 stocks per GICS sector
        (data/sp500_sectors.csv — CURRENT sector mapping, not PIT; sector
        membership is sticky so the distortion is minor, but it is a
        deviation).
    D7. Buffer/incumbency: the paper applies buffer rules and favors
        current constituents (parameters unpublished). We retain incumbents
        ranked within the top 125 while filling to 100.

ALGORITHM INTUITION:
  Pure price momentum chases whatever is hot, including speculative
  blow-offs with no earnings behind them. WAFFR is momentum with a
  quality conscience: the three price metrics reward consistent, not
  spiky, trends (nearness to the 12-month high punishes round-trips), and
  the three fundamental metrics require the rally to be backed by real,
  improving profitability (high ROE, analysts revising up, earnings
  beating their seasonal run-rate). The bet is the classic momentum
  persistence effect, filtered so the portfolio holds winners that are
  still being re-rated rather than winners that are already exhausted.

WHEN IT WORKS:
  Sustained factor regimes where momentum persists and fundamentals keep
  confirming: long earnings-driven bull markets (2012-2019, 2023-2024)
  where winners keep beating estimates. The ROE/quality leg should
  cushion the classic momentum crash by avoiding the most speculative
  names. [inferred from construction — update with observed]

WHEN IT DOESN'T:
  Momentum crashes and sharp reversals (2009, 2020 V-recovery): the
  portfolio holds last quarter's winners into the turn, and quarterly
  reconstitution is too slow to rotate. Value-led rotations where the
  winners are low-momentum deep-value names the screen structurally
  underweights. High turnover (~100%+/yr in the paper) is a real-world
  cost this backtest ignores. [inferred from construction]

PAPER-UNIQUE ITEMS:
  - Six-factor WAFFR composite (not plain 12-1 momentum): three price
    metrics + three profitability metrics, percentile-ranked 0-100 and
    weighted — differentiates from every price-only momentum file in the
    library (e.g. strategy_quantmom_fip.py, strategy_trending_value.py).
  - Fixed-count (100) equal-weight selection on the S&P 500 with quarterly
    reconstitution, incumbency buffer, and sector cap — the paper's
    portfolio-construction discipline, not a ranking-and-hold heuristic.
  - Labeled reconstruction with vintage caveat: weights from the 2014
    Canada rules; EPS-revision and earnings-surprise factors are
    repo-native proxies (D2/D3), not Morningstar's inputs.

DRAWDOWN ANATOMY (observed 1996-03-29 -> 2026-10-09):
  - Episode: GFC: peak 2008-06-20 -> trough 2009-03-09 (-51.5%, MaxDD)
    -> recovered 2011-02-04.
    Cause: momentum crash / grinding bear.
    Mechanism: the June-2008 cohort held 2007-early-2008 winners
    (energy, materials) into the crash; quarterly reconstitution could
    only rotate every 3 months while leadership inverted, and the 2009
    reversal punished the freshly rotated book again. Classic
    momentum-crash dynamics, amplified by equal weighting (no mega-cap
    cushion).
    Recovery: ~23 months. Lesson: quarterly is too slow at regime
    breaks; the quality overlay (ROE/SUE) did not prevent loading
    cyclical winners at the top.
    [observed]
  - Episode: COVID crash: peak 2020-03-05 -> trough 2020-03-23
    (-37.5%) -> recovered 2020-06-08.
    Cause: V-shaped crash.
    Mechanism: February-2020 winners (stay-at-home had not yet
    rotated in) fell with the market; the drawdown was sharp but the
    June rebalance caught the new leadership and the recovery took
    under 3 months.
    Recovery: fast. Lesson: V-shapes hurt less than grinding bears
    for quarterly momentum — the rebalance lands on the new winners
    quickly.
    [observed]
  - Episodes: 2002 double-dip (-24.2% Jul 2002, -21.9% Aug-Oct 2002)
    and 2022 (-21.2% Jun 2022): momentum worked against the book in
    both — 2002's brief recoveries whipsawed the quarterly rotation,
    and 2022's rate shock de-rated the growth-tilted winners the
    screen structurally favors (the paper's own growth-tilt warning).
    [observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NOT edited by this file — row
    to be added by the map maintainer; search "waffr")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/waffr_validation.csv (written by __main__)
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

# Explicit data sources: only yahoo/fmp names reach the price loader.
# Holdings are dynamic PIT S&P 500 members, so no fixed tickers are
# declared; prices/fundamentals/sectors come from the files below.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [
        "sp500_prices.parquet",
        "sp500_pit_prices.parquet",
        "fundamentals_ttm_pit.parquet",
        "earnrev_revision.parquet",
        "pead_sue.parquet",
    ],
    "csv": ["sp500_sectors.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
MAIN_PANEL = os.path.join(DATA, "sp500_prices.parquet")
PIT_PANEL = os.path.join(DATA, "sp500_pit_prices.parquet")
FUND_CACHE = ensure_cache("fundamentals_ttm_pit.parquet")
REV_CACHE = ensure_cache("earnrev_revision.parquet")
SUE_CACHE = ensure_cache("pead_sue.parquet")
SECTOR_MAP = os.path.join(DATA, "sp500_sectors.csv")

# Per-algorithm ticker roles.
_TICKERS = {
    "cash": "BIL",  # fallback when no eligible cohort (should be rare)
}

# ============================================================
# WAFFR MODE REGISTRY
# ============================================================
WAFFR_MODE_REGISTRY = {
    "waffr": {
        "tickers": _TICKERS,
        "label": "Morningstar Target Momentum WAFFR reconstruction: quarterly top-100 EW, S&P 500 PIT",
        "index": "sp500",
        "target_n": 100,  # Morningstar US Target Momentum target count
        "buffer": 25,  # incumbents ranked <= target_n + buffer retained
        "max_per_sector": 30,  # sector-concentration cap (documented assumption)
        # Factor weights: 2014 Canada Target Momentum construction rules
        # (vintage caveat — 2022 paper / 2025 summary confirm the six
        # factors but do not republish weights).
        "w_12m_high": 0.20,
        "w_ret_9m": 0.10,
        "w_ret_3m": 0.10,
        "w_eps_rev": 0.30,  # proxied by FMP recommendation revisions
        "w_surprise": 0.10,  # proxied by time-series SUE
        "w_roe": 0.20,
        "citation": (
            "Morningstar Target Momentum Indexes (May 2022 paper; (c) 2025 "
            "construction summary): quarterly WAFFR-ranked top-100, "
            "equal-weight, sector-constrained. Labeled reconstruction with "
            "vintage weight caveat and repo-native fundamental proxies."
        ),
    },
}

MODE_REGISTRY = WAFFR_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"WaffrMomentum": ["waffr"]}

MIN_ELIGIBLE = 50


def load_stock_panel():
    main = pd.read_parquet(ensure_cache("sp500_prices.parquet")).sort_index()
    pit = pd.read_parquet(ensure_cache("sp500_pit_prices.parquet")).sort_index()
    extra = [c for c in pit.columns if c not in main.columns]
    if extra:
        return pd.concat([main, pit[extra].reindex(main.index)], axis=1)
    return main


def _panel_at(panel, field, tickers, date):
    """Latest available row of a MultiIndex (field, ticker) panel <= date."""
    idx = panel.index[panel.index <= date]
    if len(idx) == 0:
        return pd.Series(np.nan, index=tickers, dtype=float)
    row = panel.loc[idx.max(), field]
    return row.reindex(tickers).astype(float)


class WaffrMomentum(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "WaffrMomentum":
        key = mode.lower()
        if key not in WAFFR_MODE_REGISTRY:
            raise ValueError(f"Unknown WaffrMomentum mode: {mode}")
        cfg = WAFFR_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return WaffrMomentum(tickers=tickers, mode=key, cfg=cfg, **kwargs)

    def __init__(self, tickers, mode="waffr", cfg=None, **kwargs):
        super().__init__(min_history_months=24, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.cfg = dict(cfg or WAFFR_MODE_REGISTRY["waffr"])
        self.index = self.cfg.get("index", "sp500")
        self.target_n = int(self.cfg.get("target_n", 100))
        self.buffer = int(self.cfg.get("buffer", 25))
        self.max_per_sector = int(self.cfg.get("max_per_sector", 30))
        self.cash = self.tickers["cash"]
        self.investable = []
        self._picks = {}
        self._sectors = {}

    def _load_aux(self):
        fund = pd.read_parquet(FUND_CACHE).sort_index()
        rev = pd.read_parquet(REV_CACHE).sort_index()
        sue = pd.read_parquet(SUE_CACHE).sort_index()
        sectors = {}
        if os.path.exists(SECTOR_MAP):
            sm = pd.read_csv(ensure_cache("sp500_sectors.csv"))
            sectors = dict(zip(sm["ticker"].astype(str), sm["sector"].astype(str), strict=False))
        return fund, rev, sue, sectors

    def _waffr_frame(self, mclose, fund, rev, sue, Q, members):
        """WAFFR scores (0-100 weighted) for eligible members at quarter-end Q."""
        tk = sorted(set(members) & set(mclose.columns))
        if not tk:
            return pd.DataFrame()
        mc = mclose[tk]
        pos = mc.index.get_loc(Q)

        f = {}
        # Price factors (higher = better throughout).
        f["12m_high"] = mc.iloc[pos] / mc.iloc[max(0, pos - 11) : pos + 1].max() - 1.0
        f["ret_9m"] = mc.iloc[pos] / mc.iloc[pos - 9] - 1.0 if pos >= 9 else np.nan
        f["ret_3m"] = mc.iloc[pos] / mc.iloc[pos - 3] - 1.0 if pos >= 3 else np.nan
        # Fundamental factors (PIT panels).
        roe_num = _panel_at(fund, "ni_ttm", tk, Q)
        roe_den = _panel_at(fund, "equity", tk, Q)
        with np.errstate(divide="ignore", invalid="ignore"):
            f["roe"] = (roe_num / roe_den).replace([np.inf, -np.inf], np.nan)
        f["eps_rev"] = _panel_at(rev, "rev_3m", tk, Q)  # D2 proxy
        f["surprise"] = _panel_at(sue, "sue", tk, Q)  # D3 proxy

        F = pd.DataFrame(f)
        # Eligible: all three price factors available (no zero-fill through warmup).
        elig = F[["12m_high", "ret_9m", "ret_3m"]].dropna()
        if len(elig) < MIN_ELIGIBLE:
            return pd.DataFrame()

        weights = {
            "12m_high": self.cfg["w_12m_high"],
            "ret_9m": self.cfg["w_ret_9m"],
            "ret_3m": self.cfg["w_ret_3m"],
            "eps_rev": self.cfg["w_eps_rev"],
            "surprise": self.cfg["w_surprise"],
            "roe": self.cfg["w_roe"],
        }
        ranks = pd.DataFrame(index=elig.index)
        wsum = pd.Series(0.0, index=elig.index)
        wtot = pd.Series(0.0, index=elig.index)
        for col, w in weights.items():
            col_vals = elig[col] if col in elig else F[col].reindex(elig.index)
            r = col_vals.rank(pct=True) * 100.0  # 0-100, higher = better
            ok = r.notna()
            ranks[col] = r
            wsum[ok] += r[ok] * w
            wtot[ok] += w
        waffr = wsum / wtot.replace(0.0, np.nan)
        return waffr.dropna().to_frame("waffr")

    def _select(self, waffr, incumbents):
        """Top-N by WAFFR with incumbency buffer and sector cap."""
        ranked = waffr["waffr"].sort_values(ascending=False)
        rank_pos = {t: i + 1 for i, t in enumerate(ranked.index)}
        keep_line = self.target_n + self.buffer

        def ok_add(t, chosen, sec_count):
            sec = self._sectors.get(t)
            if sec is not None and sec_count.get(sec, 0) >= self.max_per_sector:
                return False
            return True

        chosen, sec_count = [], {}
        # Pass 1: incumbents within buffer + top-ranked newcomers, in rank order.
        for t in ranked.index:
            if len(chosen) >= self.target_n:
                break
            is_inc = t in incumbents
            if is_inc and rank_pos[t] <= keep_line:
                pass
            elif not is_inc and rank_pos[t] <= self.target_n:
                pass
            else:
                continue
            if ok_add(t, chosen, sec_count):
                chosen.append(t)
                sec = self._sectors.get(t)
                if sec is not None:
                    sec_count[sec] = sec_count.get(sec, 0) + 1
        # Pass 2: fill remaining slots strictly by rank (cap still applies).
        for t in ranked.index:
            if len(chosen) >= self.target_n:
                break
            if t in chosen:
                continue
            if ok_add(t, chosen, sec_count):
                chosen.append(t)
                sec = self._sectors.get(t)
                if sec is not None:
                    sec_count[sec] = sec_count.get(sec, 0) + 1
        return chosen

    def _compute_monthly_weights(self, px_daily):
        fund, rev, sue, sectors = self._load_aux()
        self._sectors = sectors

        months = (
            px_daily[px_daily.notna().any(axis=1)]
            .groupby(px_daily[px_daily.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
            .index
        )  # last tradable day of each month (signal dates must be trading days)
        mclose = (
            px_daily[px_daily.notna().any(axis=1)]
            .groupby(px_daily[px_daily.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
        )
        mclose.index = months
        mclose = mclose.sort_index()

        quarters = [d for d in months if d.month in (3, 6, 9, 12)]
        # Need 12 month-ends of price history for the 12m-high factor.
        quarters = [d for d in quarters if mclose.index.get_loc(d) >= 12]

        all_tickers = sorted(set(px_daily.columns))
        cols = all_tickers + [self.cash]
        B = pd.DataFrame(0.0, index=months, columns=cols)
        self.investable = cols

        incumbents = set()
        for Q in quarters:
            try:
                members = set(members_on(self.index, Q.date().isoformat()))
            except Exception as e:
                print(f"  [waffr] member lookup failed for {Q.date()} ({e}); skipping quarter")
                continue
            waffr = self._waffr_frame(mclose, fund, rev, sue, Q, members)
            if waffr.empty:
                continue
            picks = self._select(waffr, incumbents)
            incumbents = set(picks)
            self._picks[Q] = picks
            if picks:
                w = 1.0 / len(picks)
                B.loc[Q, picks] = w
            else:
                B.loc[Q, self.cash] = 1.0

        # Trim warmup: no zero-filling before the first formed cohort.
        nz = B.abs().sum(axis=1)
        nz_q = nz[nz.index.isin(quarters)]
        first = nz_q[nz_q > 1e-12].index.min()
        if first is None or pd.isna(first):
            return B.iloc[0:0]
        B = B.loc[first:]
        # Carry each quarter's picks forward across the non-rebalance months:
        # a zero row means "no signal this month", not "go to cash". Without
        # this, the daily ffill in run_daily_direct would hit the zero
        # month-end rows and wipe the weights to cash mid-quarter.
        B = B.mask(B.sum(axis=1) <= 1e-12).ffill().fillna(0.0)

        # Validate weights sum to 1 on rebalance months.
        for Q in self._picks:
            if Q in B.index:
                s = B.loc[Q].sum()
                if not np.isclose(s, 1.0, atol=1e-8):
                    raise RuntimeError(f"WaffrMomentum weights sum to {s} at {Q.date()}")
        return B

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        B_m = self._compute_monthly_weights(prices_daily)
        if len(B_m) == 0:
            raise RuntimeError("WaffrMomentum: no valid cohorts formed")
        start = B_m.index.min()
        px = prices_daily.loc[start:].sort_index()
        keep = [c for c in self.investable if c in px.columns]
        X_d = px[keep].pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_m.reindex(px.index).ffill().fillna(0.0).reindex(columns=keep).fillna(0.0)
        # Convention A: B_d[t] = weights decided at close t (no lookahead);
        # the runner's B.shift(1) applies the one-day execution lag.
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        px = load_stock_panel()
        return self.run_daily_direct(px)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    for mode in WAFFR_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = WaffrMomentum.from_registry(mode)
            res = algo.run(None)
            s = compute_stats((1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod())
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  "
                f"({s['Start']} -> {s['End']})"
            )
            rows.append(
                {
                    "mode": mode,
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                    "start": str(s["Start"]),
                    "end": str(s["End"]),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "error": str(e)})
    out_path = os.path.join(DATA, "waffr_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
