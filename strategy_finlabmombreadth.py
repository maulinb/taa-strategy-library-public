#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Site: FinLab (finlab.finance), "US Momentum Strategy", published
    ~June 2026. https://finlab.finance/en/blog/us-momentum-strategy
    (FinLab is a Taiwan quant platform; this article is its US-stocks
    strategy. Same author group as the sandbox finlabrot build, but a
    DIFFERENT strategy: finlabrot = "US ETF Rotation" with a QQQ-only
    risk gate; this one adds a momentum-BREADTH gate computed on a
    stock universe and holds leveraged tech.)
  - Status: LABELED RECONSTRUCTION of a practitioner's published
    backtest (full rules on the page; gaps labeled below). The article
    reports breadth as a FILTER it evaluates; it does not publish a
    portfolio rule that trades on breadth — the breadth-gate rule
    below is OUR reconstruction, disclosed as such.
  - What we implemented (from the article):
    * Universe = top-500 US stocks by 60-day average dollar volume,
      $10 minimum price, $10M minimum daily volume; a stock is dropped
      (PIT) for 1 year after any single-day move >= +50%.
    * 12-1 momentum per stock (total return, skipping the most recent
      month). Leaders = momentum rank-percentile > 0.90 AND 12-month
      return > 0. Breadth = leaders / universe size.
    * Risk-on iff ALL hold: breadth > 8% AND QQQ close > 200-day SMA
      AND QQQ 126-day return > 0.
    * Risk-on: hold TQQQ + TECL (3x leveraged tech ETFs).
      Risk-off: a single defensive ETF chosen among IEF / GLD / SHY.
    * Monthly rebalance; 8% trailing stop ("8% touched stop"); no costs
      modeled; ~3.6x/yr turnover claimed.
  - Our deviations / labeled choices:
    (a) TQQQ/TECL split: 50/50 — the article says "hold TQQQ + TECL"
        without a split; labeled.
    (b) Defensive-ETF selection rule is in the article's downloadable
        strategy.py, NOT on the page — labeled default: the defensive
        leg with the highest 63-day total return at the rebalance
        (implemented as a 3-row shift on month-end closes).
    (c) 8% trailing stop: tracked on the strategy equity — when
        risk-on, record the peak equity since entry; if equity falls
        more than 8% below that peak, switch to the defensive leg
        until the next monthly rebalance re-evaluates. Labeled
        interpretation of "touched stop". Evaluated on daily CLOSES
        (no intraday data in the panel), and a tripped stop takes
        effect the next trading day. The peak resets at each monthly
        rebalance (the walk re-anchors the peak when new month-end
        weights take effect). Recalibration 2026-10-22 (commit
        6a06cff): the stop branch previously applied new month-end
        weights to the rebalance day's own return — a one-day
        look-ahead the nostop branch did not have, contradicting
        (e) — and its stop fallback used SHY whenever month-end fell
        on a weekend because def_picks was keyed by calendar
        month-end instead of trading day. Both fixed in 6a06cff and
        verified present in this promotion (pending-weights T+1
        deferral in the walk; def_picks keyed by trading day).
    (d) Stock panel = the repo's 786-ticker S&P 500 ever-member panel
        (data/sp500_ohlcv.parquet) as the labeled proxy for "top-500
        US stocks by dollar volume" — the volume/price/drop filters
        are applied exactly as specified. The panel's own GLD column
        is dropped at load (see (f)), leaving 785 stock names.
    (e) Execution at the month-end close (B.shift(1)); 0 bps.
    (f) GLD DOUBLE WEIGHT — FIXED 2026-10-22 (at Maulin's direction;
        was a known inherited quirk in the sandbox build and in this
        file's promotion build): the 786-ticker panel itself contains
        a GLD column (the SPDR Gold Shares ETF is a panel member; its
        Close series is price-identical to the
        finlabmombreadth_GLD_daily.csv Adj Close series, ratio 1.0000,
        daily-return corr ~1.0), so B and X carried GLD TWICE — once
        as a stock-panel column, once as the ETF column — and every
        weight assignment to "GLD" landed on both columns. When GLD
        was the defensive pick (18 of 29 risk-off months) or the stop
        fallback, the book earned ~2x the GLD daily return. The fix
        drops GLD from the stock panel at load (_load_stock_panel);
        GLD now enters exactly once, via the ETF frame, and the
        breadth universe is the remaining 785 names. This is a
        data-integrity fix, not a logic change: every signal decision
        is unchanged (risk-on 101 of 130 months, def picks GLD 76 /
        SHY 37 / IEF 17, 62 stop trips — identical before and after);
        only the doubled GLD return contribution is removed.
        Measured effect (standalone, this file): base
        43.04%/1.08/-32.92% -> 38.19%/1.07/-36.43%; nostop
        37.28%/0.85/-72.53% -> 35.73%/0.84/-72.53%.
  - Published numbers (article, 2016-06 -> 2026-06): 35.1% CAGR /
    1.46 monthly Sharpe / -21.1% MaxDD (QQQ: 19.7%/1.09/-35.6%).
    Parameters frozen on 2016-2021; OOS 2022-present: 47.3% CAGR /
    1.95 Sharpe / -13.9% MaxDD. The article includes an honest-limits
    section.
  - Validation: match the 2016-2026 window and the OOS 2022+ window
    against the published figures.
  - Measured, SANDBOX build (post-6a06cff, standalone __main__,
    2016-02-01 -> 2026-10-09 effective, n=2689d, 0 bps):
      finlabmombreadth_base    43.06% / 1.08 / -32.92%
      finlabmombreadth_nostop  37.29% / 0.85 / -72.53%
      article (2016-06->2026-06) 35.1% / 1.46 (monthly) / -21.1%
    (Pre-fix sandbox base was 40.66% / 1.08 / -36.47%; the 6a06cff
    fixes moved it to the line above. Nostop was unchanged, which
    confirms the fix touched only the stop branch.)
  - Measured, ROOT build (this file, standalone __main__,
    2016-01-29 -> 2026-10-09, n=2690d, 0 bps), POST GLD-FIX
    (deviation (f); re-measured 2026-10-22):
      finlabmombreadth_base    38.19% / 1.07 / -36.43%  (31.58x)
      finlabmombreadth_nostop  35.73% / 0.84 / -72.53%  (26.09x)
    (Pre-fix promotion build, GLD doubled: base 43.04% / 1.08 /
    -32.92% (45.64x), nostop 37.28% / 0.85 / -72.53% (29.43x). The
    root-vs-sandbox delta at promotion was -0.02pp / -0.01pp of CAGR
    with IDENTICAL final equity, MaxDD and Sharpe: the outputs are
    sliced from the first rebalance trading day (2016-01-29) instead
    of the first trading day after the calendar month-end label,
    adding one flat 1.0-equity day to n.) Sub-window numbers below
    are computed on NORMALIZED equity slices (window return =
    end/start), post-fix:
      Article window 2016-06 -> 2026-06, base: 40.42% / 1.11 / -32.82%
        vs article 35.1% / 1.46 (monthly Sharpe) / -21.1%.
      OOS 2022-01 -> 2026-10-09, base: 19.46% / 0.67 / -36.43%
        vs article OOS 47.3% / 1.95 / -13.9%.
      (The sandbox docstring's "OOS base 115.2%" figure was an
      artifact of applying the start-at-1.0 stats formula to an
      unnormalized equity slice. Full-window numbers were unaffected
      — they start at 1.0.)
  - Verdict: MIXED, and the gap is disclosed, not smoothed over: our
    implementation runs HOTTER than the article on the full window
    (38.19% CAGR vs 35.1% claimed) but with a LOWER Sharpe (daily
    1.07, monthly 1.11, vs 1.46 monthly) and a DEEPER MaxDD (-36.43%
    vs -21.1%); on the article's OOS window we run COOLER (19.46% vs
    47.3%) with the same deeper-drawdown profile. Direction and rough
    magnitude of CAGR replicate (high-30s from 3x tech + gates; the
    8% stop is load-bearing: nostop MaxDD -72.53% vs base -36.43%;
    62 stop trips; risk-on 101 of 130 rebalance months).
    Likely drivers of the remaining gap: (1) the two labeled gaps —
    the article's actual defensive-selection rule and TQQQ/TECL split
    are in the downloadable strategy.py, not on the page; (2)
    universe — ours is the 785-name large-cap panel (786 raw, GLD
    dropped per (f)), theirs is top-500 by dollar volume across ALL
    US stocks (different breadth dynamics); (3) our 63d-momentum
    defensive pick chases gold (GLD in 18 of 29 risk-off months);
    (4) the breadth-as-gate portfolio rule itself is our
    reconstruction (see Status). Faithful to the published page; the
    gaps are named.
  - PROMOTION (2026-10-22, at Maulin's direction — the
    promote-genuinely-work set): promoted from
    research/sandbox/sandbox_strategy_finlabmombreadth.py to this
    root file. Promotion changes are plumbing only — no rule,
    threshold, or universe changes:
    (1) data loads via ensure_cache: the stock panel from
        data/sp500_ohlcv.parquet (already registered in
        data/ensure_cache.py, builder data/pull_ohlcv.py — the
        identical file the sandbox read) and the six ETF frames from
        data/finlabmombreadth_<T>_daily.csv (validated sandbox copies
        copied from research/sandbox/data/; builder
        data/pull_finlabmombreadth_inputs.py and its six
        ensure_cache registrations are reported to the coordinator —
        see WHERE TO FIND RESULTS); SELF_LOADING + DATA_SOURCES
        declared; per-mode "tickers" dicts added;
    (2) month-end labels moved from calendar month-ends
        (resample("ME")) to the LAST TRADING DAY of each month via
        trading_calendar.month_end (AGENT_PROCEDURES S2.2). NOTE the
        sandbox was already stamping its decisions on trading days
        (it mapped each calendar label T to Tt = last trading day
        <= T before placing weights, and 6a06cff keyed def_picks by
        Tt); the conversion removes the calendar-label indirection —
        month_end VALUES are identical, the rebalance month set is
        unchanged (the start filter is on the month period,
        >= 2016-01), and the measured effect is nil beyond the
        one-flat-day slice difference above: same final equity, same
        MaxDD, same Sharpe in both modes (prototype-verified before
        this file was written);
    (3) from_registry copies the registry dict (.copy(), incl. the
        nested tickers dict) — the sandbox aliased it;
    (4) panel indexes are de-duplicated and normalized to
        datetime64[ns] at load;
    (5) RUNNER ENCODING for finlabmombreadth_base only: the sandbox
        returned the raw monthly weights frame as B while its equity
        came from the stop walk, so runner accounting on that B
        reproduces the NOSTOP numbers (37.28% / 0.85 / -72.53%) —
        the stop, the mode's whole point, would vanish in the
        library run. The root file returns, as B, the EFFECTIVE
        decision-date weights the walk actually traded (monthly
        decisions with stop overrides stamped on the trip date;
        see run()). Standalone equity is unchanged, and
        (B.shift(1) * (X - 1)).sum(axis=1) now reproduces it exactly
        (asserted in the CI test). finlabmombreadth_nostop returns
        its plain monthly B unchanged.
    (6) POST-PROMOTION FIX (2026-10-22, at Maulin's direction): the
        GLD double weight disclosed at promotion (SOURCE deviation
        (f)) is fixed — GLD is dropped from the stock panel at load
        and enters exactly once via the ETF frame. Signal decisions
        are identical; measured standalone numbers moved to base
        38.19% / 1.07 / -36.43% and nostop 35.73% / 0.84 / -72.53%
        (from 43.04% / 1.08 / -32.92% and 37.28% / 0.85 / -72.53%).
        Spec, CI test, paper map and PROMOTED.md updated in the same
        commit.

ALGORITHM INTUITION:
  Two independent risk gates must agree before leverage goes on. The
  BREADTH gate (are >8% of liquid stocks in strong 12-1 uptrends?)
  measures whether momentum is a market-wide phenomenon or a narrow
  story; narrow leadership + leverage is how momentum crashes happen.
  The QQQ TREND gate (QQQ > 200d SMA and positive 126d return)
  confirms the tech complex itself is healthy — TQQQ/TECL are 3x
  daily-reset instruments that decay in chop, so they may only be
  held when tech trends cleanly. When either gate fails, the book
  hides in the strongest-trending defensive asset (bonds/gold/
  cash-proxy). The bet: leveraged tech compounding during confirmed
  broad uptrends overwhelms the whipsaw cost of the gates, and the 8%
  stop truncates the left tail that leverage would otherwise create.

WHEN IT WORKS:
  Broad tech-led bull markets: 2016-2021 (the frozen-parameter
  window), 2023-2024, and the article's 2022+ OOS window (47.3%
  CAGR claimed). Breadth stays above 8%, QQQ trends, and 3x daily
  compounding works FOR the book instead of against it. Observed on
  our run (post GLD-fix): calendar 2017 +129.5%, 2019 +64.6%,
  2021 +61.8%, 2023 +90.2% (base mode).

WHEN IT DOESN'T:
  Choppy tech markets where QQQ whipsaws around its 200d SMA: the
  gates flicker monthly, the book churns between 3x tech and
  defensives, and turnover (measured post-fix ~0.34 sum|dw| per
  rebalance, ~4.1x/yr counting both legs, vs the article's ~3.6x/yr
  claim) eats the edge — real-world costs would bite here (0 bps
  modeled). Narrow mega-cap-led rallies (breadth < 8% while QQQ
  rips): the book sits in defensives and misses the move — the
  breadth gate's known opportunity cost. Volatility events faster
  than monthly (Mar-2020): the 8% stop is the only intraday defense;
  the base mode's Feb-Mar 2020 episode drew -19.79% peak-to-trough
  (post-fix) while the nostop ablation fell -72.53%.

PAPER-UNIQUE ITEMS:
  - Momentum BREADTH as a risk gate (leaders/universe > 8%), distinct
    from the finlabrot QQQ-only gate — the article's core innovation,
    and (per SOURCE) our reconstruction as a portfolio rule.
  - Triple-AND risk-on condition (breadth + QQQ trend + QQQ
    momentum).
  - 3x leveraged tech (TQQQ + TECL) as the risk-on holding — among
    the library's few 3x-leveraged-ETF strategies; the 8% stop is
    load-bearing, not decorative (nostop MaxDD -72.53%).
  - PIT 1-year drop after single-day >= 50% moves (lottery-ticket /
    meme-stock filter).
  - Honest OOS reporting in the article (params frozen 2016-2021,
    OOS 2022+ reported separately and STRONGER) — our OOS does NOT
    replicate that pattern (28.53% vs 47.3%); disclosed in SOURCE.

DRAWDOWN ANATOMY (root build, post GLD-fix, measured 2026-10-22;
[observed] = from our backtest, [reported] = from the article):
  - Episode 1 [observed]: 2025-26 drawdown — the base mode's worst.
    Peak 2025-10-08 -> trough 2026-07-23, -36.43%, NOT recovered as
    of the last bar (2026-10-09). Calendar-2026 was -0.4% to the
    data end and June 2026 was the year's worst month (-15.2%):
    a leveraged-tech/defensive whipsaw the monthly gates and the
    stop paced but did not avoid. Lesson: the strategy's live risk
    is gate/stop lag in fast tape, not slow bears.
  - Episode 2 [observed]: Feb-Mar 2020 COVID crash. Base episode
    -19.79% peak-to-trough (peak 2020-03-02 -> trough 2020-03-19,
    recovered 2020-08-06) while the nostop ablation fell -72.53%
    peak-to-trough (2020-02-19 -> 2020-03-23, recovered 2021-01-08).
    Mechanism: monthly gates cannot react intra-month; the gates
    had the book defensive into the crash and the 8% trailing stop
    (62 trips over the full run) is the only fast defense once
    risk-on. Base calendar-2020 finished +64.1%.
  - Episode 3 [observed]: 2022 tech bear. Base calendar-2022 -10.5%;
    the episode ran peak 2021-11-19 -> trough 2022-10-20, -23.67% —
    the QQQ gate kept the book mostly risk-off, but defensive/stop
    churn still bled. The article's OOS claim (-13.9% MaxDD for
    2022+) implies its gates sidestepped more of this than ours did
    [reported contrast].
  - Article MaxDD -21.1% (2016-2026) vs QQQ -35.6% — the gates +
    stop cut the drawdown nearly in half in the article's engine
    [reported]. Ours cuts QQQ's drawdown by far less (-36.43%).

WHERE TO FIND RESULTS:
  - Code: strategy_finlabmombreadth.py (root; promoted 2026-10-22).
    Sandbox original kept as record:
    research/sandbox/sandbox_strategy_finlabmombreadth.py (with the
    6a06cff recalibration fixes).
  - Spec: docs/specs/strategy_finlabmombreadth.md (builder-grade,
    per-mode parameter tables). CI test:
    tests/test_finlabmombreadth.py.
  - Source: FinLab article (URL in SOURCE; no captured page copy in
    docs/literature/web/ for this article — the finlab/ folder there
    holds the sibling ETF-rotation article).
  - Paper map: data/paper_algorithm_map.csv — one row per mode
    (finlabmombreadth_base, finlabmombreadth_nostop); rows added by
    the coordinator on the promotion commit (this file's author does
    not edit the map).
  - Data: data/sp500_ohlcv.parquet (786-ticker OHLCV panel,
    2015-01-02 -> 2026-10-09 on current cache; the GLD column is
    dropped at load, leaving 785 working stock names — see SOURCE
    deviation (f); builder data/pull_ohlcv.py, already registered
    in data/ensure_cache.py)
    + data/finlabmombreadth_<T>_daily.csv x6 for TQQQ, TECL, QQQ,
    IEF, GLD, SHY (Yahoo daily frames, header=[0,1], Adj Close;
    validated sandbox copies). Builder
    data/pull_finlabmombreadth_inputs.py (yfinance,
    start="2007-01-01") and six registrations in
    data/ensure_cache.py mapping each finlabmombreadth_<T>_daily.csv
    to it are reported to the coordinator for the promotion commit;
    the strategy calls ensure_cache() for all seven files.
  - Validation: the __main__ block below; library runner numbers in
    data/final_summary_report.strategy_finlabmombreadth.csv
    (gitignored, regenerated by scoped runs).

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
from dataclasses import dataclass

import numpy as np
import pandas as pd

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: F401
from trading_calendar import month_end  # noqa: E402

HERE = REPO_ROOT
DATA_DIR = os.path.join(HERE, "data")

# Explicit data sources (declare-then-use): the strategy self-loads the
# 786-ticker S&P 500 OHLCV panel (data/sp500_ohlcv.parquet, builder
# data/pull_ohlcv.py, already registered) and six per-ticker Yahoo
# daily frames in data/ (builder data/pull_finlabmombreadth_inputs.py;
# registrations reported to the coordinator — see WHERE TO FIND
# RESULTS). SELF_LOADING (declare-then-use exempt); the runner's
# panel is ignored.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_ohlcv.parquet"],
    "csv": [
        "finlabmombreadth_TQQQ_daily.csv",
        "finlabmombreadth_TECL_daily.csv",
        "finlabmombreadth_QQQ_daily.csv",
        "finlabmombreadth_IEF_daily.csv",
        "finlabmombreadth_GLD_daily.csv",
        "finlabmombreadth_SHY_daily.csv",
    ],
}

# ---- Article parameters ----
ADV_WIN = 60  # dollar-volume lookback for top-500
MIN_PRICE = 10.0  # $10 min price
MIN_ADV = 10e6  # $10M min daily dollar volume
DROP_DAYS = 252  # PIT drop window after a >=50% single-day move
MOM_SKIP = 21  # skip most recent month in 12-1 momentum
MOM_WIN = 252  # 12-month formation
LEADER_PCT = 0.90  # momentum rank-percentile for "leaders"
BREADTH_MIN = 0.08  # breadth gate
QQQ_SMA = 200  # QQQ trend gate
QQQ_MOM = 126  # QQQ momentum gate
DEF_WIN = 63  # defensive-leg selection lookback (labeled)
STOP = 0.08  # 8% trailing stop (labeled)

ETF_UNIVERSE = ["TQQQ", "TECL", "QQQ", "IEF", "GLD", "SHY"]
DEFENSIVE = ["IEF", "GLD", "SHY"]
RISK_ON = ["TQQQ", "TECL"]


def _load_stock_panel():
    """Daily closes + dollar volume for the 786-ticker panel.

    GLD de-duplication (fix, 2026-10-22, at Maulin's direction): the
    raw panel carries a GLD column, but GLD is one of this strategy's
    tradable ETF legs, priced from its own CSV in _load_etf_panel().
    Keeping both put GLD in B and X twice and doubled every GLD
    weight (see SOURCE deviation (f)). GLD is dropped from the stock
    side here, so the working stock panel is the remaining 785 names
    and each ticker appears exactly once downstream.
    """
    px = pd.read_parquet(ensure_cache("sp500_ohlcv.parquet"))
    closes = px["Close"].astype(float)
    dvol = (px["Volume"].astype(float) * closes).replace(0, np.nan)
    closes = closes.sort_index()
    closes = closes[~closes.index.duplicated(keep="first")]
    dvol = dvol.sort_index()
    dvol = dvol[~dvol.index.duplicated(keep="first")]
    closes = closes.drop(columns=["GLD"], errors="ignore")
    dvol = dvol.drop(columns=["GLD"], errors="ignore")
    # Datetime-resolution convention: normalize to datetime64[ns].
    closes.index = pd.to_datetime(closes.index).tz_localize(None).as_unit("ns")
    dvol.index = pd.to_datetime(dvol.index).tz_localize(None).as_unit("ns")
    return closes, dvol


def _load_etf_panel() -> pd.DataFrame:
    """Daily adjusted closes for the 6 ETFs (risk-on pair, gate, defensives)."""
    frames = {}
    for t in ETF_UNIVERSE:
        df = pd.read_csv(
            ensure_cache(f"finlabmombreadth_{t}_daily.csv"),
            index_col=0,
            parse_dates=True,
            header=[0, 1],
        )
        df.index = pd.to_datetime(df.index, errors="coerce")
        df = df[~df.index.isna()]
        lvl0 = "Adj Close" if "Adj Close" in df.columns.get_level_values(0) else "Close"
        s = df.xs(lvl0, axis=1, level=0).iloc[:, 0].astype(float)
        s = s[~s.index.duplicated(keep="first")]
        frames[t] = s.rename(t)
    etf = pd.DataFrame(frames).sort_index()
    etf = etf[~etf.index.duplicated(keep="first")]
    etf = etf[etf.index.dayofweek < 5]
    etf.index = pd.to_datetime(etf.index).tz_localize(None).as_unit("ns")
    return etf


# ============================================================
# FINLAB MOMENTUM-BREADTH MODE REGISTRY (2 modes)
# ============================================================
FINLABMB_MODE_REGISTRY = {
    "finlabmombreadth_base": {
        "label": "FinLab US momentum-breadth, 8% trailing stop (article rule)",
        "tickers": {"universe_panel": "sp500_ohlcv.parquet", "risk_on": RISK_ON, "defensive": DEFENSIVE, "gate": "QQQ"},
        "use_stop": True,
        "citation": ("FinLab (2026) 'US Momentum Strategy', finlab.finance/en/blog/us-momentum-strategy."),
    },
    "finlabmombreadth_nostop": {
        "label": "FinLab US momentum-breadth, no trailing stop (ablation)",
        "tickers": {"universe_panel": "sp500_ohlcv.parquet", "risk_on": RISK_ON, "defensive": DEFENSIVE, "gate": "QQQ"},
        "use_stop": False,
        "citation": ("FinLab (2026), stop-loss ablation."),
    },
}

MODE_REGISTRY = FINLABMB_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"FinLabMomBreadth": ["finlabmombreadth_base", "finlabmombreadth_nostop"]}


@dataclass
class FinLabMomBreadthResults:
    B: pd.DataFrame
    X: pd.DataFrame
    equity: pd.Series


class FinLabMomBreadth(Algo):
    """FinLab (2026) US momentum-breadth: triple-AND risk gate; 3x tech
    risk-on, defensive ETF risk-off; monthly + 8% trailing stop."""

    # Self-loading: run() ignores the runner's panel and loads its own
    # panel + ETF frames via ensure_cache (see DATA_SOURCES).
    SELF_LOADING = True

    def __init__(self, use_stop=True, mode="finlabmombreadth_base", **kwargs):
        super().__init__(min_history_days=MOM_WIN + 30, **kwargs)
        self.use_stop = use_stop
        self.mode = mode
        self.config = FINLABMB_MODE_REGISTRY[mode].copy()

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "FinLabMomBreadth":
        key = mode.lower()
        if key not in FINLABMB_MODE_REGISTRY:
            raise ValueError(f"Unknown FinLab breadth mode: {mode}")
        cfg = FINLABMB_MODE_REGISTRY[key].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        kwargs.pop("mode", None)
        return FinLabMomBreadth(use_stop=cfg["use_stop"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> FinLabMomBreadthResults:
        closes, dvol = _load_stock_panel()
        etf = _load_etf_panel()
        idx = closes.index.intersection(etf.index)
        closes, dvol, etf = closes.loc[idx], dvol.loc[idx], etf.loc[idx]
        rets = closes.pct_change()

        # Last-trading-day month-ends (S2.2): month_end() returns the
        # resample("ME").last() VALUES labeled by the last trading day
        # present in each month, not the calendar month-end.
        me = month_end(closes, "last")
        me_etf = month_end(etf, "last")
        # Same month set as the sandbox (its calendar labels were
        # >= 2016-01-31): filter on the month PERIOD so the Jan-2016
        # rebalance (last trading day 2016-01-29) is kept.
        rdates = me.index[me.index.to_period("M") >= pd.Period("2016-01", "M")]

        # Precompute daily series
        adv60 = dvol.rolling(ADV_WIN, min_periods=ADV_WIN).mean()
        mom = closes.shift(MOM_SKIP) / closes.shift(MOM_WIN) - 1.0  # 12-1
        ret12m = closes / closes.shift(252) - 1.0
        big_up = rets >= 0.50  # single-day >=50% (PIT drop trigger)
        qqq_sma = etf["QQQ"].rolling(QQQ_SMA, min_periods=QQQ_SMA).mean()
        qqq_mom = etf["QQQ"] / etf["QQQ"].shift(QQQ_MOM) - 1.0
        def_mom = me_etf[DEFENSIVE] / me_etf[DEFENSIVE].shift(DEF_WIN // 21) - 1.0

        # NOTE: GLD enters exactly once — via ETF_UNIVERSE. Its
        # stock-panel column was dropped at load (_load_stock_panel);
        # see SOURCE deviation (f) for the de-duplication fix.
        cols = list(closes.columns) + ETF_UNIVERSE
        B = pd.DataFrame(0.0, index=idx, columns=cols)

        risk_flags = {}
        def_picks = {}
        for T in rdates:
            # T IS the last trading day of the month (month_end labels).
            # --- Universe: top-500 by 60d ADV, price/volume filters, PIT drop
            a = adv60.loc[T].dropna()
            px = closes.loc[T]
            elig = a[(a >= MIN_ADV) & (px.reindex(a.index) >= MIN_PRICE)].index
            drop = big_up.loc[T - pd.Timedelta(days=DROP_DAYS) : T].any()
            elig = elig[~drop.reindex(elig).fillna(False)]
            elig = a.loc[elig].nlargest(500).index.tolist()
            if len(elig) < 50:
                risk_on = False
            else:
                m = mom.loc[T, elig].dropna()
                r12 = ret12m.loc[T, elig].dropna()
                common = m.index.intersection(r12.index)
                if len(common) >= 50:
                    pct = m.loc[common].rank(pct=True)
                    leaders = pct[(pct > LEADER_PCT) & (r12.loc[common] > 0)].index
                    breadth = len(leaders) / len(common)
                    qqq_ok = etf["QQQ"].loc[T] > qqq_sma.loc[T] and qqq_mom.loc[T] > 0
                    risk_on = (breadth > BREADTH_MIN) and bool(qqq_ok)
                else:
                    risk_on = False
            risk_flags[T] = bool(risk_on)
            # --- Defensive pick (labeled): highest 63d momentum
            dm = def_mom.loc[T].dropna()
            def_pick = dm.idxmax() if len(dm) else "SHY"
            def_picks[T] = def_pick  # keyed by trading day (stop lookup)
            # --- Set monthly weights
            if risk_on:
                B.loc[T, "TQQQ"] = 0.5
                B.loc[T, "TECL"] = 0.5
            else:
                B.loc[T, def_pick] = 1.0

        # Expand to daily; apply the 8% trailing stop day-by-day.
        Bm = B.loc[rdates]
        Bd = Bm.reindex(idx, method="ffill").fillna(0.0)
        Xg = pd.concat([closes, etf], axis=1).pct_change().add(1.0).fillna(1.0)
        Xg = Xg.loc[idx]
        self._risk_flags = risk_flags
        self._def_picks = def_picks
        self._stop_trips = 0
        if self.use_stop:
            # Walk forward: track peak since risk-on entry; stop -> defensive.
            # Execution is T+1, exactly as in the nostop branch and as
            # docstring (e) states (B.shift(1)): weights decided at a
            # month-end close earn returns from the NEXT trading day,
            # and a stop tripped at a close likewise takes effect the
            # next day. (Recalibration fix 6a06cff, 2026-10-22: this
            # branch previously applied new month-end weights to the
            # rebalance day's own return — a one-day look-ahead the
            # nostop branch did not have.)
            # B_out records the EFFECTIVE decision-date weights (the
            # walk's post-close decision each day: the pending monthly
            # weights on a rebalance date, the defensive override on a
            # stop date, otherwise the carried weights), so that the
            # runner's (B.shift(1) * (X - 1)).sum(axis=1) reproduces
            # this equity exactly — see the PROMOTION note (5).
            port = pd.Series(0.0, index=idx)
            B_out = pd.DataFrame(0.0, index=idx, columns=Bd.columns)
            w = Bd.iloc[0].copy()
            in_risk = w[["TQQQ", "TECL"]].sum() > 0
            peak_eq = 1.0
            eq = 1.0
            stop_pick = "SHY"
            pending = None  # (weights, is_risk, def_pick) for next day
            for i, t in enumerate(idx):
                if pending is not None:
                    w, in_risk, stop_pick = pending
                    peak_eq = eq
                    pending = None
                r = float((w * (Xg.loc[t] - 1.0)).sum())
                eq *= 1.0 + r
                port.iloc[i] = r
                if in_risk:
                    peak_eq = max(peak_eq, eq)
                    if eq < peak_eq * (1.0 - STOP):
                        # stop touched -> defensive until next rebalance
                        w = pd.Series(0.0, index=Bd.columns)
                        w[stop_pick] = 1.0
                        in_risk = False
                        self._stop_trips += 1
                if t in Bm.index and Bm.loc[t].abs().sum() > 0:
                    nw = Bm.loc[t].copy()
                    pending = (nw, bool(nw[["TQQQ", "TECL"]].sum() > 0), def_picks.get(t, "SHY"))
                B_out.loc[t] = pending[0] if pending is not None else w
            equity = (1.0 + port).cumprod()
        else:
            B_out = Bd
            port = (Bd.shift(1) * (Xg - 1.0)).sum(axis=1)
            equity = (1.0 + port.fillna(0.0)).cumprod()
        first = rdates[0]
        return FinLabMomBreadthResults(
            B=B_out.loc[B_out.index >= first], X=Xg.loc[Xg.index >= first], equity=equity.loc[equity.index >= first]
        )


__all__ = ["FinLabMomBreadth", "FINLABMB_MODE_REGISTRY", "FinLabMomBreadthResults", "MODE_REGISTRY"]


# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        cagr = float(eq.iloc[-1] ** (252.0 / n) - 1.0)
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, maxdd

    for _smoke_mode in FINLABMB_MODE_REGISTRY:
        _smoke_algo = FinLabMomBreadth.from_registry(_smoke_mode)
        _res = _smoke_algo.run()
        _c, _s, _d = _stats(_res.equity)
        print(f"{_smoke_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} (n={len(_res.equity)})", flush=True)
    print("article 2016-06->2026-06: 35.1% / 1.46 / -21.1%; OOS 2022+: 47.3% / 1.95 / -13.9%")
    print("sandbox post-fix: base 43.06% / 1.08 / -32.92%; nostop 37.29% / 0.85 / -72.53%")
