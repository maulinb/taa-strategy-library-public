#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QUALITY MINUS JUNK (QMJ) on S&P 500 point-in-time members.

Academic basis: Asness, Frazzini & Pedersen (2019), "Quality Minus Junk",
Review of Accounting Studies 24, 34-112. The paper defines quality as the
average of four composite z-scores:

  PROFITABILITY: gross profits/assets, ROE, ROA, cash flow/assets,
                 gross margin, low accruals
  GROWTH:        5-year growth in each profitability measure
  SAFETY:        low beta, low leverage, low bankruptcy risk (Ohlson O /
                 Altman Z), low ROE volatility
  PAYOUT:        payout ratio, net equity/debt issuance, total payout/profits

QMJ is long the top 30% quality stocks and short the bottom 30% within each
region, rebalanced monthly. Headline result: QMJ earns a significant risk-
adjusted return across 24 countries; US QMJ Sharpe ~0.7. Quality and momentum
combine well (the paper documents a quality-momentum combination).

What we implemented (monthly, S&P 500 PIT members):
  - PROF: mean of z(grossProfit_TTM/totalAssets), z(netIncome_TTM/assets),
          z(operatingCashFlow_TTM/assets). grossProfit/assets is the paper's
          headline profitability proxy.
  - GROW: z(5y growth in grossProfit_TTM; 3y fallback where <5y history).
          Paper: 5y growth in profitability measures.
  - SAFE: mean of z(-totalDebt/totalAssets), z(-beta_1y vs SPY).
          Paper: low leverage + low beta (+ bankruptcy risk, ROE vol —
          omitted, no PIT data).
  - PAYOUT: mean of z(net buyback = -dlog(shares_out, 1y)),
            z(dividend yield TTM when available, 2015+).
          Paper: payout ratio + net issuance; we use buyback yield +
          dividend yield, same economics.
  - QUALITY = mean of available component z-scores (need >=3 of 4).
  - All fundamentals point-in-time via FMP acceptedDate (reporting lag);
    TTM sums from the latest accepted quarter; no lookahead.
  - Monthly rebalance: long top tercile / short bottom tercile, equal
    weight within each leg, gross 2x zero-net (paper: 30%/30%).

Modes:
  qmj_longshort   — paper-style long/short terciles, monthly rebalance
  qmj_longonly    — long-only top tercile (for long-only mandates)
  qmj_qualitymom  — (z(quality)+z(12m momentum, 1m lag))/2, then long/short
                    terciles (paper's quality+momentum combination)

CITATIONS:
  - Asness, Frazzini & Pedersen (2019), "Quality Minus Junk", Review of
    Accounting Studies 24, 34-112. US QMJ Sharpe ~0.7, significant across
    24 countries, 1957-2016.

ASSUMPTIONS (flagged):
  - A1: Universe is S&P 500 PIT members (paper: CRSP US large caps +
    24 countries). Ours is narrower and US-only.
  - A2: Profitability uses 3 ratios (paper: 6). Growth uses gross-profit
    growth only (paper: growth in all 5 profitability measures).
  - A3: Safety omits bankruptcy risk and ROE volatility (no PIT data);
    uses leverage + price beta only.
  - A4: Payout uses buyback yield + dividend yield (2015+); pre-2015 it is
    buyback yield only. Paper uses payout ratio + net equity AND debt
    issuance; we omit debt issuance.
  - A5: Growth is 5y with a 3y fallback (paper: 5y). Fallback keeps the
    backtest start near 2004 instead of 2008.
  - A6: Price panel holds ~503 tickers (survivors + current members);
    delisted historical constituents without price history cannot be
    picked — same data-coverage caveat as the other stock-picker
    strategies (direction ambiguous, likely flatters).
  - A7: No transaction costs, no financing cost on the short leg, no
    short rebate (engine semantics).
  - A8: Z-scores are cross-sectional each month, winsorized at +/-3.

SOURCE:
  - Paper: Asness, Frazzini & Pedersen (2019), "Quality Minus Junk",
    Review of Accounting Studies 24, 34-112. https://doi.org/10.1007/s11142-018-9470-2
  - Status: rules replicated from the published paper (quality composite
    definition, tercile sorts, monthly rebalance); component set adapted
    to our PIT data (A2-A4).
  - What we implemented: monthly QMJ long/short tercile sort on a
    profitability/growth/safety/payout quality composite, S&P 500 PIT.
  - Our deviations: S&P 500 PIT universe (paper: CRSP + 24 countries);
    3-ratio profitability, gross-profit growth, leverage+beta safety,
    buyback+dividend payout (A2-A4); 3y growth fallback (A5).
  - Validation: paper reports US QMJ Sharpe ~0.7 (1957-2016). Ours on
    S&P 500 PIT, 2012-10-31 -> 2026-10-09: qmj_longshort -1.49% / -0.15 /
    -38.88%; qmj_longonly 12.20% / 0.83 / -32.97%; qmj_qualitymom -1.59% /
    -0.12 / -43.67%. Mean monthly quality IC +0.0136; long-short spread
    +2 to +4%/yr 2013-2022, -7.5%/yr 2023-2026 (junk rally).
    VERDICT: the long-short factor did NOT replicate on this
    window/universe — the quality LONG leg works (12.20%/0.83), the
    short junk leg fails post-2022. Keep as a documented failed
    replication of the long-short factor; qmj_longonly is the keeper.

ALGORITHM INTUITION:
  Bets that "quality" — profitable, growing, safe, shareholder-friendly
  firms — earns a persistent premium over "junk", and that the premium is
  not explained by market beta. The paper's mechanism: quality stocks are
  underpriced because investors overpay for lottery-like junk and
  underweight boring compounders; the long/short construction isolates
  the characteristic from market direction.

WHEN IT WORKS:
  Flight-to-quality episodes and junk selloffs — the paper shows QMJ
  doing well when low-quality stocks crash (2000-02, 2008). Quality
  compounds in steady markets; the short junk leg pays in drawdowns.

WHEN IT DOESN'T:
  Junk rallies / sharp reversals — the paper documents QMJ's worst
  episodes in violent rebounds (e.g. 2009) when the short junk leg
  squeezes. Also lags in narrow speculative melt-ups where junk leads.

PAPER-UNIQUE ITEMS:
  - Quality as an EQUAL average of four z-score composites
    (profitability / growth / safety / payout) — not a single ratio.
  - Gross profits over assets as the headline profitability measure
    (Novy-Marx 2013 lineage, adopted by the paper).
  - 5-year growth in profitability (not price momentum) as the growth leg.
  - Monthly rebalanced 30%/30% long/short tercile sorts within region.
  - Documented quality+momentum combination (our qmj_qualitymom mode).

DRAWDOWN ANATOMY (measured 2012-10-31 -> 2026-10-09):
  - Episode 1 (qmj_longshort): peak 2020-03-18, trough 2026-06-22,
    -38.88%, NOT recovered. Cause: not one crash but a grinding bleed —
    the short junk leg rallied relentlessly 2023-2026 (unprofitable /
    meme-stock rally; subperiod long-short spread -7.5%/yr 2023-2026 vs
    +2 to +4%/yr 2013-2022). Mechanism: quality factor's known failure
    mode — violent junk rallies squeeze the short book. [observed]
  - Episode 2 (qmj_qualitymom): peak 2016-01-20, trough 2024-01-02,
    -43.67%, NOT recovered. Cause: same short-leg bleed compounded by
    momentum whipsaws; the combo never recovered its 2016 high.
    [observed]
  - Episode 3 (qmj_longonly): peak 2020-02-19, trough 2020-03-23,
    -32.97%, recovered 2020-06-08. Cause: COVID crash — but quality
    held up RELATIVELY (Feb-2020: top tercile -7.2% vs bottom tercile
    -9.6%), the paper's flight-to-quality mechanism working as
    advertised. [observed]
  Lesson: on this window the quality long leg is the robust piece
  (12.20%/0.83); every long-short drawdown comes from the short junk
  leg. Do NOT promote the long-short modes as validated.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for strategy_qmj.py —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window; after next full run)
  - Strategy-specific: run `python3 strategy_qmj.py` (validation output)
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

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
FUND_CACHE = "fundamentals_pit_q.csv"  # PIT quarterly fundamentals (FMP)
DIVY_CACHE = "divyield_ttm.csv"  # monthly TTM dividend-yield panel

BETA_WIN = 252  # 1y daily beta vs SPY (safety leg)
MIN_NAMES = 40  # minimum valid quality scores to form a sort


# ============================================================
# MODE REGISTRY
# ============================================================
QMJ_MODE_REGISTRY = {
    "qmj_longshort": {
        "label": "QMJ long/short terciles: long top-quality third, short "
        "bottom-quality (junk) third, monthly rebalance",
        "citation": "Asness, Frazzini & Pedersen (2019), RAS: US QMJ Sharpe ~0.7, significant across 24 countries.",
        "tickers": {"cash": None},  # zero-net long/short; no cash leg
        "mode": "longshort",
    },
    "qmj_longonly": {
        "label": "QMJ long-only: top-quality tercile only, monthly rebalance",
        "citation": "Long-only variant of Asness, Frazzini & Pedersen (2019) QMJ for long-only mandates.",
        "tickers": {"cash": None},  # uninvested weight sits in 0
        "mode": "longonly",
    },
    "qmj_qualitymom": {
        "label": "Quality+momentum: (z(quality)+z(12m momentum))/2, long/short terciles, monthly rebalance",
        "citation": "Asness, Frazzini & Pedersen (2019): quality and momentum combine well.",
        "tickers": {"cash": None},
        "mode": "qualitymom",
    },
}


# ============================================================
# DATA LOADING
# ============================================================
_panel_cache = {}


def _load_panels():
    """Daily close panel (S&P 500 PIT tickers) + SPY daily for beta."""
    if "panels" in _panel_cache:
        return _panel_cache["panels"]
    px = pd.read_parquet(ensure_cache("sp500_prices.parquet")).sort_index()
    px.columns = [c.replace(".", "-") for c in px.columns]
    spy = (
        pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True, usecols=["Date", "SPY"])["SPY"]
        .dropna()
        .sort_index()
    )
    _panel_cache["panels"] = (px, spy)
    return _panel_cache["panels"]


def _zscore_winsor(df, cap=3.0):
    """Cross-sectional z-score per row, winsorized at +/-cap."""
    mu = df.mean(axis=1)
    sd = df.std(axis=1).replace(0.0, np.nan)
    z = df.sub(mu, axis=0).div(sd, axis=0)
    return z.clip(-cap, cap)


def _build_quality_panel():
    """
    Monthly quality-score panel (months x tickers), point-in-time.

    Returns (quality, mom12, meta) where quality is the composite z-score,
    mom12 the 12m momentum z (1m lag) for the quality_momentum mode, and
    meta a dict of diagnostics.
    """
    if "quality" in _panel_cache:
        return (_panel_cache["quality"], _panel_cache["mom12"], _panel_cache["qmeta"])

    f = pd.read_csv(ensure_cache(FUND_CACHE), parse_dates=["date", "acceptedDate"])
    # Normalize ticker naming to match price panel.
    f["symbol"] = f["symbol"].str.replace(".", "-", regex=False)

    inc_vars = ["grossProfit", "netIncome", "operatingCashFlow", "revenue", "weightedAverageShsOutDil"]
    bal_vars = ["totalAssets", "totalStockholdersEquity", "totalDebt"]

    inc = (
        f[f["stmt"] == "income-statement"]
        .sort_values(["symbol", "date"])
        .drop_duplicates(["symbol", "date"], keep="last")
    )
    bal = (
        f[f["stmt"] == "balance-sheet-statement"]
        .sort_values(["symbol", "date"])
        .drop_duplicates(["symbol", "date"], keep="last")
    )

    # --- TTM sums per symbol (quarterly, ordered by fiscal date) ---
    ttm_parts, bal_parts, meta_rows = [], [], []  # noqa: F841 -- tuple/annotated/multi-target assign; left as-is
    for sym, g in inc.groupby("symbol"):
        g = g.sort_values("date")
        ttm = g[["date", "acceptedDate"] + inc_vars].copy()
        for v in ["grossProfit", "netIncome", "operatingCashFlow", "revenue"]:
            ttm[v + "_ttm"] = pd.to_numeric(ttm[v], errors="coerce").rolling(4, min_periods=4).sum().values
        gp = pd.to_numeric(ttm["grossProfit_ttm"], errors="coerce")
        ttm["gp_g5"] = gp / gp.shift(20) - 1.0  # 5y growth (paper)
        ttm["gp_g3"] = gp / gp.shift(12) - 1.0  # 3y fallback (A5)
        bad = (gp <= 0) | (gp.shift(20) <= 0)
        ttm.loc[bad, "gp_g5"] = np.nan
        bad3 = (gp <= 0) | (gp.shift(12) <= 0)
        ttm.loc[bad3, "gp_g3"] = np.nan
        shs = pd.to_numeric(ttm["weightedAverageShsOutDil"], errors="coerce")
        # net buyback yield: positive when shares shrink (good = quality)
        ttm["buyback"] = -(np.log(shs / shs.shift(4)))
        ttm["symbol"] = sym
        ttm_parts.append(
            ttm[
                [
                    "symbol",
                    "date",
                    "acceptedDate",
                    "grossProfit_ttm",
                    "netIncome_ttm",
                    "operatingCashFlow_ttm",
                    "gp_g5",
                    "gp_g3",
                    "buyback",
                ]
            ]
        )
    inc_ttm = pd.concat(ttm_parts, ignore_index=True)

    for sym, g in bal.groupby("symbol"):
        g = g.sort_values("date")
        b = g[["date", "acceptedDate"] + bal_vars].copy()
        for v in bal_vars:
            b[v] = pd.to_numeric(b[v], errors="coerce")
        b["symbol"] = sym
        bal_parts.append(b)
    bal_w = pd.concat(bal_parts, ignore_index=True)

    # --- Monthly availability via acceptedDate (no lookahead) ---
    px, _ = _load_panels()
    months = pd.date_range(
        px.index[0].to_period("M").to_timestamp("M"), px.index[-1].to_period("M").to_timestamp("M"), freq="ME"
    )
    tickers = list(px.columns)
    n_m, n_t = len(months), len(tickers)
    tpos = {t: i for i, t in enumerate(tickers)}

    def _monthly_panel(value_df, col):
        """merge_asof per symbol: latest quarter accepted by each month."""
        out = np.full((n_m, n_t), np.nan)
        for sym, g in value_df.groupby("symbol"):
            j = tpos.get(sym)
            if j is None:
                continue
            g = g.sort_values("acceptedDate").dropna(subset=["acceptedDate"])
            vals = pd.to_numeric(g[col], errors="coerce")
            if vals.notna().sum() == 0:
                continue
            s = pd.Series(vals.values, index=pd.to_datetime(g["acceptedDate"])).sort_index()
            s = s[~s.index.duplicated(keep="last")]
            al = pd.Series(s.values, index=s.index).reindex(months, method="ffill")
            out[:, j] = al.values
        return pd.DataFrame(out, index=months, columns=tickers)

    gp_ttm = _monthly_panel(inc_ttm, "grossProfit_ttm")
    ni_ttm = _monthly_panel(inc_ttm, "netIncome_ttm")
    ocf_ttm = _monthly_panel(inc_ttm, "operatingCashFlow_ttm")
    assets = _monthly_panel(bal_w, "totalAssets")
    debt = _monthly_panel(bal_w, "totalDebt")
    g5 = _monthly_panel(inc_ttm, "gp_g5")
    g3 = _monthly_panel(inc_ttm, "gp_g3")
    buyback = _monthly_panel(inc_ttm, "buyback")

    # --- Price-based pieces: 1y beta vs SPY, 12m momentum ---
    px_m = px[px.notna().any(axis=1)].resample("ME").last()
    rets_d = px.pct_change(fill_method=None)
    _, spy = _load_panels()
    spy_r = spy.pct_change(fill_method=None)
    common = rets_d.index.intersection(spy_r.index)
    beta = pd.DataFrame(np.nan, index=months, columns=tickers)
    for m in months:
        win = common[(common <= m)][-BETA_WIN:]
        if len(win) < 126:
            continue
        R = rets_d.loc[win].values  # (T, N)
        mk = spy_r.loc[win].values
        ok = np.isfinite(mk)
        R, mk = R[ok], mk[ok]
        Rc = R - np.nanmean(R, axis=0, keepdims=True)
        mc = mk - mk.mean()
        denom = mc @ mc
        if denom <= 0:
            continue
        b = np.full(R.shape[1], np.nan)
        good = np.isfinite(Rc).all(axis=0)
        b[good] = (Rc[:, good].T @ mc) / denom
        beta.loc[m] = b
    mom12 = px_m.shift(1) / px_m.shift(13) - 1.0  # 12m return, 1m lag
    mom12 = mom12.reindex(months)

    # --- Dividend yield panel (2015+) ---
    dy = pd.read_csv(ensure_cache(DIVY_CACHE), index_col=0, parse_dates=True).sort_index()
    dy.columns = [c.replace(".", "-") for c in dy.columns]
    dy = dy.reindex(months).reindex(columns=tickers)

    # --- Components (cross-sectional z each month) ---
    with np.errstate(divide="ignore", invalid="ignore"):
        gpa = gp_ttm / assets
        roa = ni_ttm / assets
        cfoa = ocf_ttm / assets
        lev = debt / assets
        growth = g5.where(g5.notna(), g3)  # 5y primary, 3y fallback (A5)

    z_gpa, z_roa, z_cfoa = (_zscore_winsor(gpa), _zscore_winsor(roa), _zscore_winsor(cfoa))
    prof_n = z_gpa.notna().astype(int) + z_roa.notna().astype(int) + z_cfoa.notna().astype(int)
    PROF = (z_gpa.fillna(0) + z_roa.fillna(0) + z_cfoa.fillna(0)) / prof_n.replace(0, np.nan)
    PROF[prof_n < 2] = np.nan

    GROW = _zscore_winsor(growth)

    z_lev = _zscore_winsor(-lev)  # low leverage = safe
    z_beta = _zscore_winsor(-beta)  # low beta = safe
    safe_n = z_lev.notna().astype(int) + z_beta.notna().astype(int)
    SAFE = (z_lev.fillna(0) + z_beta.fillna(0)) / safe_n.replace(0, np.nan)
    SAFE[safe_n < 1] = np.nan

    z_bb = _zscore_winsor(buyback)  # net buyback = payout
    z_dy = _zscore_winsor(dy)  # dividend yield (2015+)
    pay_n = z_bb.notna().astype(int) + z_dy.notna().astype(int)
    PAYOUT = (z_bb.fillna(0) + z_dy.fillna(0)) / pay_n.replace(0, np.nan)
    PAYOUT[pay_n < 1] = np.nan

    comp_n = PROF.notna().astype(int) + GROW.notna().astype(int) + SAFE.notna().astype(int) + PAYOUT.notna().astype(int)
    QUALITY = (PROF.fillna(0) + GROW.fillna(0) + SAFE.fillna(0) + PAYOUT.fillna(0)) / comp_n.replace(0, np.nan)
    QUALITY[comp_n < 3] = np.nan

    # PIT membership mask
    pit_mask = pd.DataFrame(False, index=months, columns=tickers)
    for m in months:
        pit = set(members_on("sp500", m.date()))
        cols = [c for c in tickers if c in pit]
        if cols:
            pit_mask.loc[m, cols] = True
    QUALITY = QUALITY.where(pit_mask)
    mom12z = _zscore_winsor(mom12.where(pit_mask))

    n_valid = QUALITY.notna().sum(axis=1)
    meta = {"months": months, "n_valid": n_valid, "n_comp": comp_n, "tickers": tickers}
    _panel_cache["quality"] = QUALITY
    _panel_cache["mom12"] = mom12z
    _panel_cache["qmeta"] = meta
    return QUALITY, mom12z, meta


# ============================================================
# STRATEGY
# ============================================================
class QMJAlgo(Algo):
    PIT_MANAGED_UNIVERSE = True  # #25: loads own panel; runner supplies minimal frame
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "QMJAlgo":
        key = mode.lower()
        if key not in QMJ_MODE_REGISTRY:
            raise ValueError(f"Unknown QMJ mode: {mode}")
        cfg = QMJ_MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        qmode = cfg.pop("mode")
        return QMJAlgo(mode=key, tickers=tickers, qmode=qmode, **kwargs)

    def __init__(self, mode="qmj_longshort", tickers=None, qmode="longshort", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        # Ticker ROLES live in config; logic never uses ticker literals.
        self.tickers = dict(tickers) if tickers else {}
        self.qmode = qmode
        self.investable = []
        self._diag = {}

    # --------------------------------------------------------
    def _compute_monthly_weights(self, px_daily):
        quality, mom12z, meta = _build_quality_panel()
        months = meta["months"]
        tickers = meta["tickers"]
        self.investable = tickers
        B = pd.DataFrame(0.0, index=months, columns=tickers)

        for m in months:
            q = quality.loc[m].dropna()
            if self.qmode == "qualitymom":
                mz = mom12z.loc[m].reindex(q.index).dropna()
                q = q.loc[mz.index]
                score = (q + mz.loc[q.index]) / 2.0
            else:
                score = q
            if len(score) < MIN_NAMES:
                continue
            order = score.sort_values(ascending=False)
            n3 = max(1, len(order) // 3)
            longs = order.index[:n3]
            shorts = order.index[-n3:]
            if self.qmode == "longonly":
                B.loc[m, longs] = 1.0 / len(longs)
            else:
                B.loc[m, longs] = 1.0 / len(longs)
                B.loc[m, shorts] = -1.0 / len(shorts)
            self._diag[m] = {
                "n": len(score),
                "n_long": len(longs),
                "n_short": 0 if self.qmode == "longonly" else len(shorts),
            }
        # Signal dates: calendar month-ends -> last tradable day of the month
        # (signal dates must be real trading days).
        _td = (
            px_daily[px_daily.notna().any(axis=1)]
            .groupby(px_daily[px_daily.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
            .index
        )
        _td_by_p = pd.Series(_td.values, index=_td.to_period("M"))
        B.index = pd.DatetimeIndex([_td_by_p.get(p, d) for d, p in zip(B.index, B.index.to_period("M"), strict=True)])
        return B

    def compute_valid_start_date(self, prices_daily):
        _, _, meta = _build_quality_panel()
        ok = meta["n_valid"] >= MIN_NAMES
        first_m = ok.index[ok][0]
        months_d = prices_daily[prices_daily.notna().any(axis=1)].resample("ME").last().index
        return max(first_m, months_d[0])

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
        # single-stock sleeve: load constituent panel internally
        px, _ = _load_panels()
        return self.run_daily_direct(px)


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("QUALITY MINUS JUNK — validation vs Asness, Frazzini & Pedersen (2019)")
    print("Paper: US QMJ Sharpe ~0.7, significant risk-adjusted return across")
    print("24 countries, 1957-2016; quality+momentum combine well.")
    print("=" * 72)
    quality, _, meta = _build_quality_panel()
    nv = meta["n_valid"]
    print(
        f"Quality panel: {quality.index[0].date()} -> "
        f"{quality.index[-1].date()}, median valid names/month: "
        f"{nv.median():.0f}"
    )
    for mode in QMJ_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        algo = QMJAlgo.from_registry(mode)
        res = algo.run(None)
        eq = res.equity
        stats = compute_stats(eq)
        diag = algo._diag
        avg_n = np.mean([d["n"] for d in diag.values()]) if diag else float("nan")
        print(
            f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"CAGR {stats['CAGR']:.2%}  Sharpe {stats['Sharpe']:.2f}  "
            f"MaxDD {stats['MaxDD']:.2%}  avg names/sort {avg_n:.0f}",
            flush=True,
        )
    print(
        "\nTest = level vs paper (QMJ Sharpe ~0.7), qualitymom vs longshort, "
        "and longonly vs longshort (short-leg contribution)."
    )


if __name__ == "__main__":
    main()
