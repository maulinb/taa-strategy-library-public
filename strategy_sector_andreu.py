#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Andreu, Swinkels & Tjong-A-Tjoe (2013), "Can exchange traded
    funds be used to exploit industry and country momentum?", Financial
    Markets and Portfolio Management 27(2), 127-148. SSRN 1150972.
    (Paper year CONFIRMED 2013 via AgnosticInvesting AgPa #73 summary of
    the published text; no public code exists - verified by code hunt.)
  - What the paper actually does (recovered 2026-10-10 from the AgPa #73
    summary of the published text - the builder's original spec below was
    WRONG on four points, now corrected):
    * Jegadeesh-Titman (1993) J/K methodology: rank by J-month return,
      hold K months. Worked example in the text: (J=12, K=3).
    * LONG-SHORT (not long-only): each month invest 1/K of capital in the
      single best index (long) and 1/K in the single worst (short);
      overlapping cohorts - at t=0 invest 1/3 in the best, at t=1 another
      1/3 in the then-best, at t=3 exit the first cohort, etc.
    * Universe: 9 S&P 500 sector ETFs (XLB XLE XLF XLI XLK XLP XLU XLV XLY -
      XLC/XLRE did not exist yet). ETF sample: Dec 1998 - Dec 2009.
    * NO skip of the most recent month is stated ("highest 12-month
      momentum"). We implement skip=0 as the paper spec.
  - Paper headline: industry-ETF long-short avg 0.27-0.67%/mo across J/K
    specs (~3-8%/yr simple), "about 5%/yr excess"; country up to 1%/mo.
    Break-even costs 0.65%/trade (industry) - far above our 2bps.
  - Status: labeled reconstruction of the J/K long-short (paper-faithful);
    andreu_mom kept as a practitioner long-only variant (NOT the paper).
  - Our deviations from the paper:
    * Entry at next trading day (paper presumably month-end close; we use
      close-only data). Convention A (fixed 2026-10-14): cohort weights are
      recorded AT the signal month-end (decision weights) and the single
      execution shift (runner's B.shift(1), mirrored in run_daily_direct)
      puts the position on from the next trading day - the first P&L
      accrues over the next trading day. Previously the cohort was
      recorded starting the next trading day, so the runner double-lagged
      execution by an extra day (runner printed -1.23%/-0.47% vs the
      documented -0.69%/-0.41%); the ranking/sizing/holding logic is
      unchanged. The Oct 14 fix covered only the J/K branch: the top-N
      branch (andreu_mom) kept its pre-shifted B_d until the 2026-11-14
      forensic-audit fix, which records top-N decisions at the signal
      month-end like J/K (see _prepare). Standalone and runner now agree
      exactly on andreu_mom.
    * 2bps/trade costs (paper reports gross; notes break-even 0.65%).
    * Country leg not implemented (no country-ETF panel in shared data).
  - Validation (2026-10-10, monthly signals, 2bps; timing fixed to
    Convention A 2026-10-14 - runner path now matches these economics;
    re-run 2026-11-14, data to 2026-10-29, after the top-N
    Convention-A fix below):
      andreu_jk12_3 (paper worked example, J=12/K=3, 9 ETFs):
        paper window ->2009-12: avg +0.44%/mo  INSIDE paper's 0.27-0.67%/mo
        full 1999-12->2026-10: CAGR -0.56% / Sharpe -0.02 / MaxDD -72.60%
        (standalone, net of 2bps; runner Convention-A path, gross)
        runner 2019-06-28->2026-11-13: 5.25%/0.18/-54.98% (was 4.57%/
        0.16/-54.98% on the Nov 11 run to 2026-11-10; J/K branch
        untouched by this fix — the move is the 3-day window extension,
        terminal +5.3% on the Nov 10-13 energy rally; common-window
        equity differs 0.0047 max). Runner window starts 2019 because
        the declared 11-ETF universe (XLC valid from 2018-06-19) must
        be complete before the 12m formation starts, and the
        overlapping cohorts build up from there — so runner J/K
        figures are NOT the standalone full-window figures.
      andreu_jk6_3 (paper robustness range, J=6/K=3, 9 ETFs):
        paper window ->2009-12: avg +0.48%/mo  INSIDE paper's range
        full 1999-06->2026-10: CAGR -0.73% / Sharpe -0.03 / MaxDD -70.16%
        (standalone, net of 2bps)
        runner 2018-12-31->2026-11-13: 1.25%/0.05/-56.08% (was 1.23%/
        0.05/-56.08% Nov 11; J/K branch untouched, move is data
        vintage only).
      andreu_mom (long-only top-3 12-1 monthly, 11 ETFs - practitioner):
        2000-01-31->2026-10-29: 9.80%/0.52/-48.02% (standalone, net of
        2bps; standalone now equals the runner path exactly — before
        this fix the runner earned new weights one trading day late per
        month and printed lower; the 2026-10-10 standalone figure was
        9.63%/0.51/-48.43%).
        runner 2019-07-31->2026-11-13: 16.25%/0.83/-31.50% (was
        15.07%/0.77/-32.07% on the Nov 11 run, window 2019-08-01->
        2026-11-10; on the common window to 2026-11-10 the fix alone
        lifts terminal +6.1%; the fix also moves the first signal one
        month-end earlier, 2019-08-01 -> 2019-07-31).
        (The "~5%/yr excess" was NEVER claimed for a long-only strategy.)

ALGORITHM INTUITION:
  Industry momentum with real ETF prices: each month, rank the 9 sector
  ETFs by trailing J-month return; go long the winner and short the loser,
  sizing each cohort at 1/K and holding K months so K overlapping cohorts
  are always live. Winners keep winning (slow information diffusion across
  linked firms); losers keep losing. The paper's contribution is showing
  the anomaly survives real-world ETF frictions (spreads << break-even).

WHEN IT WORKS / WHEN IT DOESN'T:
  Works: the paper's 1998-2009 window - persistent sector leadership with
  clean winner/loser separation (our J12/K3: +0.44%/mo avg in-window).
  Doesn't work: post-2009 the long-short edge DECAYS to ~zero (full-window
  CAGR -0.7% to -0.4% across J/K specs) - momentum crowding / arbitrage
  away, consistent with the AgPa robustness flag (results sensitive to
  small formation/holding changes). Sharp V-reversals (2009, 2020) crush
  the short leg; the strategy has -70%+ MaxDD - the paper reports average
  monthly returns, not drawdowns.

PAPER-UNIQUE ITEMS:
  - J/K overlapping cohorts with 1/K gradual build-up (NOT monthly
    top-N rebalance); LONG-SHORT (NOT long-only); single best/worst per
    cohort (NOT top-3); 9 ETFs (NOT 11); Dec 1998-Dec 2009 ETF window.
  - Break-even cost analysis (0.65%/trade industry) instead of deducted
    costs; bid-ask spreads below break-even => harvestable.
  - Robustness red flag (ours + AgPa): small J/K/skip changes move
    paper-window avg/mo from 0.26% to 0.75% - inside AND outside the
    paper's 0.27-0.67% range. Fragile, not robust.

DRAWDOWN ANATOMY (observed 2026-10-10):
  - J/K long-short, 2008-2009: MaxDD -72.6% (J12/K3). Cause: momentum
    crash - March-April 2009 V-reversal; the short leg (financials/losers)
    explodes upward while the long leg lags. Mechanism: L/S momentum is
    structurally short the reversal. Lesson: the paper's monthly averages
    hide tail risk; size accordingly or don't run it.
  - andreu_mom long-only, 2008: -48.43%. Standard momentum drawdown.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search andreu)
  - Strategy-specific validation: data/sectorandreu_validation_YYYYMMDD.csv
    (written by main())
  - Inputs: data/sector_etf_prices_11.parquet (11 XL* daily closes)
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
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "BIL",
        "XLB",
        "XLC",
        "XLE",
        "XLF",
        "XLI",
        "XLK",
        "XLP",
        "XLRE",
        "XLU",
        "XLV",
        "XLY",
    ],
    "fmp": [],
    "fred": [],
    "parquet": ["sector_etf_prices_11.parquet"],
    "csv": [".csv"],
}

REPO_DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
PANEL_11 = os.path.join(REPO_DATA, "sector_etf_prices_11.parquet")

SECTOR_ETFS_11 = ["XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY", "XLRE"]
# Paper's 9-ETF universe (XLC/XLRE did not exist in the paper window)
ETF9 = ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"]

COST_BPS = 0.0002  # 2bps on turnover (paper: break-even 0.65%/trade)

# Per-algorithm ticker roles - the single place to update tickers.
_TICKERS = {"cash": "BIL"}


# ============================================================
# DATA LOADERS
# ============================================================
def load_sector_panel(universe):
    if not os.path.exists(PANEL_11):
        raise FileNotFoundError(f"Missing {PANEL_11}")
    px = pd.read_parquet(PANEL_11)
    return px[universe].sort_index()


def momentum_J(px: pd.DataFrame, J: int, skip: int = 0) -> pd.DataFrame:
    """J-month momentum signal at each month-end.

    signal(t) = P(t-skip)/P(t-skip-J) - 1, known at month-end t. NaN unless
    all J+skip month-end closes are valid (no backfill through warmup).
    Paper spec: skip=0 ("highest J-month momentum", no skip stated).
    """
    pxm = month_end(px[px.notna().any(axis=1)], "last")
    mom = pxm.pct_change(J).shift(skip)
    need = J + skip
    cnt = pxm.notna().rolling(need, min_periods=need).sum()
    mom[cnt < need] = np.nan
    return mom


def build_jk_weights(px: pd.DataFrame, J: int, K: int, skip: int = 0, long_short: bool = True) -> pd.DataFrame:
    """Paper-faithful J/K overlapping cohorts (Andreu et al. 2013).

    Each month-end t: rank by J-month return; long 1/K in the single best
    (and, if long_short, short 1/K in the single worst); hold K months.
    Dollar-neutral when long_short (gross 2.0, net 0).

    Convention A (repo-wide, fixed 2026-10-14): B_d carries DECISION
    weights - the cohort is recorded at the last trading day at/before the
    signal's calendar month-end label t (momentum_J labels bins by calendar
    month-end, which is often a weekend), and the runner (or
    run_daily_direct) applies the single one-day execution shift, so the
    first P&L accrues over the next trading day. The recorded span ends on
    the trading day BEFORE the K-month window's last day, so that after the
    shift the position lands exactly on [t_sig+1, end] with K live cohorts
    and no boundary overlap. (Before the fix the cohort was recorded
    starting the next trading day, so the runner's shift double-lagged
    execution by an extra day.)
    """
    mom = momentum_J(px, J, skip)
    cols = list(px.columns)
    sig = [t for t in mom.index if mom.loc[t].notna().all() and (px.index > t).any()]
    B_d = pd.DataFrame(0.0, index=px.index, columns=cols)
    for t in sig:
        m = mom.loc[t]
        w, l = m.idxmax(), m.idxmin()
        # t is the CALENDAR month-end label (resample("ME")); the signal's
        # prices are the last trading day at/before t - record the decision
        # there so the runner's shift executes from the signal close.
        t_sig = px.index[px.index <= t][-1]
        end = px.index[px.index <= t + pd.offsets.MonthEnd(0) + pd.offsets.MonthEnd(K)][-1]
        # last recorded day: the trading day BEFORE `end`, so the runner's
        # B.shift(1) lands the position's last day exactly on `end`
        # (K live cohorts, no boundary overlap)
        last = px.index[px.index < end][-1]
        B_d.loc[t_sig:last, w] += 1.0 / K
        if long_short:
            B_d.loc[t_sig:last, l] -= 1.0 / K
    return B_d


def build_topn_weights(px: pd.DataFrame, form: int = 12, skip: int = 1, n_top: int = 3) -> pd.DataFrame:
    """Practitioner variant: top-N_TOP long-only, monthly rebalance."""
    mom = momentum_J(px, form, skip)
    cols = list(px.columns)
    Bm = pd.DataFrame(0.0, index=mom.index, columns=cols)
    for t in mom.index:
        m = mom.loc[t].dropna().reindex(cols).dropna()
        if len(m) < n_top:
            continue
        picks = m.sort_values(ascending=False).index[:n_top]
        Bm.loc[t, picks] = 1.0 / n_top
    return Bm


# ============================================================
# MODE REGISTRY
# ============================================================
MODE_REGISTRY = {
    "andreu_jk12_3": {
        "tickers": _TICKERS,
        "J": 12,
        "K": 3,
        "skip": 0,
        "long_short": True,
        "universe": ETF9,
        "label": "Paper spec (J=12,K=3 worked example): L/S overlapping, 9 ETFs",
    },
    "andreu_jk6_3": {
        "tickers": _TICKERS,
        "J": 6,
        "K": 3,
        "skip": 0,
        "long_short": True,
        "universe": ETF9,
        "label": "Paper robustness range (J=6,K=3): L/S overlapping, 9 ETFs",
    },
    "andreu_mom": {
        "tickers": _TICKERS,
        "J": 12,
        "skip": 1,
        "n_top": 3,
        "long_short": False,
        "universe": SECTOR_ETFS_11,
        "label": "Practitioner variant (NOT the paper): long-only top-3 12-1, monthly, 11 ETFs",
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"SectorAndreuAlgo": ["andreu_jk12_3", "andreu_jk6_3", "andreu_mom"]}


# ============================================================
# STRATEGY
# ============================================================
class SectorAndreuAlgo(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "SectorAndreuAlgo":
        key = mode.lower()
        if key not in MODE_REGISTRY:
            raise ValueError(f"Unknown andreu mode: {mode}")
        cfg = MODE_REGISTRY[key].copy()
        return SectorAndreuAlgo(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="andreu_jk12_3", config=None, **kwargs):
        super().__init__(**kwargs)
        self.config = config if config is not None else {}
        self.mode = mode
        self._px = None
        self._B_d = None
        # True when _B_d holds Convention-A DECISION weights (runner /
        # run_daily_direct must apply the single execution shift); False
        # when _B_d is already execution-shifted position weights.
        self._B_is_decision = True

    def _prepare(self, prices_daily=None):
        if prices_daily is None and self._px is not None:
            return self._px, self._B_d
        cfg = self.config
        universe = cfg.get("universe", SECTOR_ETFS_11)
        if prices_daily is not None:
            px = prices_daily[[c for c in universe if c in prices_daily.columns]]
        else:
            px = load_sector_panel(universe)
        if cfg.get("long_short", True):
            B_d = build_jk_weights(px, J=cfg.get("J", 12), K=cfg.get("K", 3), skip=cfg.get("skip", 0), long_short=True)
            self._B_is_decision = True  # decision weights, shift downstream
        else:
            Bm = build_topn_weights(px, form=cfg.get("J", 12), skip=cfg.get("skip", 1), n_top=cfg.get("n_top", 3))
            cols = list(px.columns)
            # Convention A (fixed 2026-11-14, forensic audit batch 2):
            # record the DECISION at t_sig (last trading day at/before the
            # signal's month-end label; Bm is already labeled by last
            # trading days via month_end(px, "last"), so t_sig == t) and let
            # the single execution shift (runner / run_daily_direct) put
            # the position on from the next trading day — exactly like the
            # J/K branch. Previously B_d was ffill'd then shifted here, so
            # the runner shifted a second time and earned new weights one
            # trading day late per month.
            # (Init with NaN so ffill carries each decision forward until
            # the next signal; 0.0 would block the fill.)
            B_d = pd.DataFrame(np.nan, index=px.index, columns=cols)
            for t in Bm.index:
                t_sig = px.index[px.index <= t][-1]
                B_d.loc[t_sig] = Bm.loc[t]
            B_d = B_d.ffill().fillna(0.0)
            self._B_is_decision = True
        # no pre-history weights
        nz = B_d.abs().sum(axis=1)
        first = nz[nz > 1e-12].index[0]
        B_d = B_d.loc[first:]
        px = px.loc[first:].sort_index()
        if prices_daily is None:
            self._B_d = B_d
            self._px = px
        return px, B_d

    def compute_valid_start_date(self, prices_daily=None) -> pd.Timestamp:
        _, B_d = self._prepare(prices_daily)
        return B_d.index[0]

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        px, B_d = self._prepare(prices_daily)
        cols = list(B_d.columns)
        X_d = px[cols].pct_change().add(1.0).fillna(1.0)
        turnover = B_d.diff().abs().sum(axis=1).fillna(0.0) / 2.0
        # Convention A: both branches carry DECISION weights (the top-N
        # branch was fixed 2026-11-14 to record decisions at the signal
        # month-end like J/K), so the single execution shift is applied
        # here (same as the runner).
        B_eff = B_d.shift(1) if self._B_is_decision else B_d
        port = (B_eff * (X_d - 1)).sum(axis=1).fillna(0.0) - turnover * COST_BPS
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.turnover_ = turnover
        res.port_rets_ = port
        return res

    def run(self, S=None, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


# ============================================================
# MAIN - validation
# ============================================================
def main():
    from utils_plotting import compute_stats, plot_standard_dashboard

    px11 = load_sector_panel(SECTOR_ETFS_11)
    print(f"Sector panel: {px11.shape} {px11.index[0].date()} -> {px11.index[-1].date()}")

    rows = []
    for mode, cfg in MODE_REGISTRY.items():
        algo = SectorAndreuAlgo.from_registry(mode)
        print(f"\n>>> {mode}: {cfg['label']}")
        res = algo.run_daily_direct()
        port = res.port_rets_.dropna()
        eq = (1 + port).cumprod()
        s = compute_stats(eq)
        to = res.turnover_
        to_yr = to.sum() / (len(to) / 252.0)
        print(f"  window {eq.index[0].date()} -> {eq.index[-1].date()}")
        print(f"  FULL  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  MaxDD {s['MaxDD']:.2%}  TO/yr {to_yr:.1f}x")
        pw = port.loc[:"2009-12-31"]
        if len(pw):
            sp = compute_stats((1 + pw).cumprod())
            mo = month_end(pw, "sum").mean()
            print(
                f"  PAPER-WINDOW ->2009-12-31: avg/mo {mo:.3%}  CAGR {sp['CAGR']:.2%}  "
                f"Sharpe {sp['Sharpe']:.2f}  MaxDD {sp['MaxDD']:.2%}"
            )
            if cfg.get("long_short"):
                print("  (paper Table 8 industry-ETF range: 0.27-0.67%/mo; headline ~5%/yr excess)")
        rows.append(
            dict(
                mode=mode,
                start=str(eq.index[0].date()),
                end=str(eq.index[-1].date()),
                CAGR=s["CAGR"],
                Sharpe=s["Sharpe"],
                MaxDD=s["MaxDD"],
                turnover_yr=to_yr,
                paper_window_avg_mo=(month_end(pw, "sum").mean() if len(pw) else np.nan),
            )
        )

        out_png = os.path.join(os.path.dirname(REPO_DATA), "plots", f"strategy_sector_andreu_{mode}.png")
        os.makedirs(os.path.dirname(out_png), exist_ok=True)
        try:
            if cfg.get("long_short"):
                # dollar-neutral: benchmark is a flat 1.0 line
                beq = pd.Series(1.0, index=eq.index)
            else:
                beq = eq
            plot_standard_dashboard(eq, beq, port_rets=port, weights=res._B, title=f"Andreu {mode}")
            import matplotlib.pyplot as plt

            plt.savefig(out_png, dpi=110, bbox_inches="tight")
            plt.close()
            print(f"  plot -> {out_png}")
        except Exception as e:
            print(f"  plot skipped: {e}")

    out = os.path.join(REPO_DATA, f"sectorandreu_validation_{pd.Timestamp.now():%Y%m%d}.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nWrote {out}")


if __name__ == "__main__":
    main()
