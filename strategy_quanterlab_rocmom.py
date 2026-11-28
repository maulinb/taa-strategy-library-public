"""Quanter Lab ROC-timed momentum — semiannual S&P 500 steepest-trend momentum
with walk-forward 20-day rate-of-change entry/exit timing.

SOURCE:
  - Practitioner research article: Serhat Girgin (Quanter Lab),
    "Unhinged Momentum Against Timed Momentum: The Rate of Change,
    Applied to Time It and to Tame It",
    https://quanterlab.com/research/unhinged-momentum-against-timed-momentum-the-rate-of-change-applied-to-time-it
    (study window 2006-2025; featured on Quantocracy 2026-10-22).
  - This is a LABELED RECONSTRUCTION / original research: the article
    publishes complete rules and headline figures; the walk-forward
    optimizer is re-implemented here from the spec.
  - Published targets (2006->2025, prices EXCLUDE dividends, 0.1% cost per
    trade, Sharpe on joined daily path with no cash rate taken off):
    unhinged momentum 11.2% CAGR / Sharpe 0.50 / -77% MaxDD;
    timed momentum 8.0% CAGR / Sharpe 0.52 / -33% MaxDD;
    SPY 8.8% CAGR / Sharpe 0.53 / -56% MaxDD.
  - Validation: ours-vs-published below (labeled deviations noted).

ALGORITHM INTUITION:
  Semiannual cross-sectional momentum: every January and July, rank the
  S&P 500 (as then constituted) by the steepness of each stock's 126-day
  log-price trend and hold the ten steepest. The "timed" variant adds a
  per-stock 20-trading-day rate-of-change gate: a stock is held only
  while its ROC agrees with the trend — buy when ROC crosses above an
  entry level, sell when it crosses below an exit level. The two levels
  are NOT hand-set: before each six months, a 25-pair grid
  (entry {0,2,4,6,8}% x exit {0,-2,-4,-6,-8}%) is run on the SAME ten
  stocks over the prior 730 calendar days and the best-Sharpe pair is
  locked in for the next six months (pure walk-forward). The bet: the
  ROC gate sacrifices upside in smooth trends to cut the crash leg,
  where steep-trend momentum concentrates in whatever just broke.

WHEN IT WORKS / WHEN IT DOESN'T (per the article):
  Works: in falling six-month stretches the timed variant beat the
  unhinged variant in 9 of 13 periods (2008: timed -23% vs unhinged
  -61% vs SPY -38%); the ROC check exits commodity-break-type
  collapses within weeks. Fails: in rising stretches timed beat
  unhinged only 3 of 27 times — the strongest stocks dip often on the
  way up and each dip whipsaws the check out until prices recover
  (2013: unhinged +61.0% vs timed +23.5%). From 2010 the gate is a
  large drag: unhinged 17.2%/yr vs timed 8.0%/yr vs SPY 12.0%/yr. For
  each unit of risk neither variant beat SPY (Sharpes 0.50/0.52/0.53).

PAPER-UNIQUE ITEMS:
  - 126-trading-day OLS slope of LOG closes x252 (annualized pace),
    top 10 steepest — fixed, untuned.
  - Semiannual rebalance on the FIRST TRADING DAY of January and July
    (40 tests, 2006-2025) — not monthly.
  - 20-trading-day ROC = 100*(close/close[-20] - 1); buy on cross from
    below entry to above; sell on cross from above exit to below; long
    only; signal read at the close, position held from that close.
  - 25-pair level grid, walk-forward: best Sharpe over prior 730
    calendar days on the same ten stocks, pair fixed for the next six
    months (19 different pairs chosen across the 40 tests; most common
    entry 0% / exit -4%, chosen 6 times).
  - Each stock gets a fixed tenth of the money; out-of-trade tenths
    wait in CASH earning 0% (the article's rule — see SOURCE above;
    the `_tbill` twins earn the 3-month T-bill rate instead, same
    mechanics); every trade pays 0.1% of its value; prices exclude
    dividends in the article's tests.
  - DUAL CASH (Nov 20, 2026): the article's "cash earning 0%" is the
    paper-faithful rule, so the two modes above are UNCHANGED and two
    `_tbill` twins are added alongside: same rules, cash earns the
    3-month T-bill rate via a synthetic TBILL series from FRED DTB3
    (BIL the fund starts 2007-05-30 and would truncate the 2006
    start). The twins are separate modes, each its own row; the paper
    modes stay bit-identical.

DRAWDOWN ANATOMY (article, 2006-2025 — observed):
  Unhinged -77% (May 2008 -> Mar 2009): the July-2008 ten were
  concentrated in oil/gas/coal/steel (6 of 10) — the commodity-boom
  break hit the steepest trends hardest; unhinged lost 61% in 2008.
  Timed -33% (Oct 2007 -> Mar 2009): the ROC gate sold most names
  within weeks of the break (timed 2008: -23%). SPY -56%.
  Mechanism: steep-slope selection IS concentration in the current
  leadership cohort, so leadership inversions are the loss engine;
  the timing gate converts the crash into whipsaw drag in normal
  years. Lesson (article's): timed momentum is a calmer way to hold
  momentum, not a better risk-adjusted one.

WHERE TO FIND RESULTS:
  - Measured 2006-01-02->2025-12-31 (40 semiannual tests, 0.1% costs,
    Convention-A daily): qlab_unhinged 14.21% CAGR / 0.59 Sharpe /
    -70.82% MaxDD vs paper 11.2% / 0.50 / -77%; qlab_timed 7.50% /
    0.50 / -30.98% vs paper 8.0% / 0.52 / -33% (avg equity 56.9% vs
    paper 59%; 1,876 trades); SPY 10.88% / 0.63 / -53.54% vs paper
    8.8% / 0.53 / -56%. Level differences are the labeled dividend
    deviation (adjusted closes vs article's ex-div prices: SPY +2.1pp,
    unhinged +3.0pp, timed +1.2pp on 43%-cash exposure).
  - DUAL CASH (Nov 20, 2026): the `_tbill` twins earn the 3-month
    T-bill rate on idle cash (synthetic TBILL from FRED DTB3 — BIL
    starts 2007-05-30, would truncate the 2006 start). Runner trial
    Nov 20, 2026 (Nov-20 panel, 0 omitted): qlab_unhinged_tbill
    14.42% / 0.49 / -70.74% — IDENTICAL to the paper mode (no period
    ever sits in cash: all 40 periods have 10 picks, max CASH weight
    0.0, B bit-identical); qlab_timed_tbill 9.05% / 0.55 / -28.53%
    vs qlab_timed 8.49% / 0.51 / -30.07% (+0.56pp CAGR, MaxDD 1.54pp
    shallower). Standalone: timed_tbill 8.03% / 0.54 / -29.46% vs
    timed 7.50% / 0.50 / -30.98% (+0.53pp); mean CASH 44.5% (paper
    43.1%), 1,908 trades (paper 1,876). Same ten picks in every
    period; the walk-forward optimizer re-optimizes on TBILL
    economics and picks a different level pair in 5 of 40 periods
    (e.g. 2008-07-01: (2%, -4%) -> (2%, -2%); 2025-01-01: (6%, -8%)
    -> (8%, 0%)). Paper modes bit-identical before/after (runner
    14.42%/8.49% both trials; standalone timed 7.50% reproduced).
  - Structural signature replicates: timed beat unhinged in 9/11
    down-periods (paper 9/13) and only 3/29 up-periods (paper 3/27);
    2008: unhinged -56.2% (paper -61%), timed -10.8% (paper -23%),
    SPY -37.6% (paper -38%); optimizer chose 18 distinct level pairs
    (paper 19). Verdict: VALIDATED-WITH-DISCLOSED-GAPS.
  - Findings recorded in ~/workspace/goals/
    full-strategy-library-run-and-ranked-results/hidden_files/
    research_lane_community_2026-10-23.md (this sweep).
  - Builder spec: docs/specs/strategy_quanterlab_rocmom.md.
  - Web source capture: docs/literature/web/quanterlab-roc-momentum/
    source.md.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs. If in
  doubt, mark a section "needs review" rather than leaving it wrong.
"""

import os
import sys

import numpy as np
import pandas as pd

# Promotion fix (2026-10-24): at root, the repo root IS this file's
# directory. The sandbox version went up three levels (research/
# sandbox/) and would have pointed outside the repo after promotion.
REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: E402,F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402
from data.investable_universe import members_on  # noqa: E402
from result import AlgoResult  # noqa: E402,F401

# Explicit data sources (declare-then-use): the strategy self-loads the
# PIT price panel (data/taa_prices.csv, builder data/pull_taa_prices.py)
# plus S&P 500 membership history (data/membership/sp500.csv), and the
# FRED DTB3 series (data/fred_cache.csv) for the synthetic TBILL cash
# leg of the `_tbill` twins (Nov 20, 2026).
# PIT_MANAGED_UNIVERSE (declare-then-use exempt); the runner's panel
# is ignored by run().
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": ["DTB3"],
    "parquet": [],
    "csv": ["taa_prices.csv", "membership/sp500.csv"],
}

DATA_DIR = os.path.join(REPO_ROOT, "data")


# ============================================================
# SYNTHETIC T-BILL CASH LEG (dual-cash `_tbill` twins, Nov 20, 2026)
# ============================================================
# Same PIT-fixed construction as strategy_ivy.py /
# strategy_kalmantrend.py: monthly simple return = (DTB3 annualized
# %) / 12, spread evenly (geometric) across the month's trading days,
# accruing at the rate observed at the end of month m-1. BIL the fund
# starts 2007-05-30 and would truncate the 2006 start, so the
# synthetic series preserves the full window. Fails loudly if the
# FRED series is missing — never silently degrades to zero-yield cash.
from functools import lru_cache  # noqa: E402


@lru_cache(maxsize=1)
def _load_dtb3():
    """Daily 3-month T-bill rate (annualized %, FRED DTB3), local cache."""
    from data_loader import load_fred_with_fallback

    dtb3 = load_fred_with_fallback("DTB3", csv_path=os.path.join(DATA_DIR, "fred_cache.csv"), force_local=True)
    if dtb3 is None or dtb3.dropna().empty:
        raise ValueError("FRED DTB3 unavailable — cannot build T-bill leg.")
    return dtb3.ffill()


def _synthetic_tbill_prices(dates: pd.DatetimeIndex, dtb3: pd.Series) -> pd.Series:
    """Daily synthetic T-bill total-return price series (see above)."""
    dtb3 = dtb3.reindex(dates).ffill().bfill()
    me = dtb3.dropna(how="all").groupby(dtb3.dropna(how="all").index.to_period("M")).tail(1)
    me.index = pd.DatetimeIndex(me.index).to_period("M").to_timestamp("M")
    monthly_ret = me / 100.0 / 12.0
    # Shift by one month: month m's accrual uses month m-1's month-end
    # rate. The first month has no prior rate; the bfill below covers
    # that single edge month.
    monthly_ret = monthly_ret.set_axis(monthly_ret.index.to_period("M")).shift(1)
    monthly_ret.index = monthly_ret.index.to_timestamp("M")
    month_end = dates.to_period("M").to_timestamp("M")
    months = pd.DatetimeIndex(sorted(set(month_end)))
    r_m = monthly_ret.reindex(months).ffill().bfill()
    n_days = month_end.value_counts()
    r_m_day = r_m.reindex(month_end).to_numpy()
    n_day = n_days.reindex(month_end).to_numpy()
    r_d = (1.0 + r_m_day) ** (1.0 / n_day) - 1.0
    return pd.Series(1.0 + r_d, index=dates).cumprod()


def _tbill_daily_rets(dates: pd.DatetimeIndex) -> pd.Series:
    """Daily synthetic TBILL returns aligned to `dates` (0 on day 0)."""
    tbill_px = _synthetic_tbill_prices(dates, _load_dtb3())
    return tbill_px.pct_change(fill_method=None).fillna(0.0)


SLOPE_WINDOW = 126  # trading days for the steepest-trend sort
ROC_WINDOW = 20  # trading days for the rate-of-change check
OPT_CAL_DAYS = 730  # calendar days of walk-forward history per period
TOP_N = 10  # steepest-trend holdings
TRADE_COST = 0.001  # 0.1% of traded value, per article
ENTRY_GRID = (0.0, 2.0, 4.0, 6.0, 8.0)  # percent
EXIT_GRID = (0.0, -2.0, -4.0, -6.0, -8.0)  # percent
FIRST_YEAR, LAST_YEAR = 2006, 2025  # article window; 40 tests
VALID_END = pd.Timestamp("2025-12-31")  # validation window end (labeled)


# ============================================================
# QUANTERLAB ROC MODE REGISTRY
# ============================================================
QLAB_MODE_REGISTRY = {
    "qlab_unhinged": {
        "label": "Unhinged momentum: top-10 steepest 126d log-slope S&P 500 "
        "(PIT), equal-weight buy-and-hold per 6-month test",
        "timed": False,
        "cash": "CASH",  # article: out-of-trade cash earns 0%
        "tickers": {},  # universe is the PIT S&P 500 panel, not fixed tickers
    },
    "qlab_timed": {
        "label": "Timed momentum: same ten, 20d-ROC entry/exit with "
        "walk-forward 25-pair grid (best Sharpe on prior 730 "
        "calendar days), 1/10 per position, cash earns 0",
        "timed": True,
        "cash": "CASH",  # article: "cash earning 0%"
        "tickers": {},
    },
    "qlab_unhinged_tbill": {
        "label": "Unhinged momentum, T-bill cash: same ten, equal-weight "
        "buy-and-hold per 6-month test; idle cash earns the 3-month "
        "T-bill rate (synthetic TBILL from FRED DTB3)",
        "timed": False,
        "cash": "TBILL",  # library cash principle, Nov 20, 2026
        "tickers": {},
    },
    "qlab_timed_tbill": {
        "label": "Timed momentum, T-bill cash: same ten, 20d-ROC entry/exit "
        "with walk-forward 25-pair grid, 1/10 per position; out-of-trade "
        "tenths earn the 3-month T-bill rate (synthetic TBILL from FRED DTB3)",
        "timed": True,
        "cash": "TBILL",  # library cash principle, Nov 20, 2026
        "tickers": {},
    },
}
MODE_REGISTRY = QLAB_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"QuanterLabROC": ["qlab_unhinged", "qlab_timed", "qlab_unhinged_tbill", "qlab_timed_tbill"]}


def _load_panel():
    """PIT price panel: taa_prices.csv (adjusted = total-return closes),
    trading days only. S&P 500 membership comes from
    data.investable_universe.members_on (#33)."""
    taa_path = ensure_cache("taa_prices.csv")
    px = pd.read_csv(taa_path, index_col=0, parse_dates=True)
    px.index = pd.to_datetime(px.index).tz_localize(None).as_unit("ns")
    px = px[~px.index.duplicated(keep="first")].sort_index()
    px = px[px.index.dayofweek < 5]
    return px


def _signal_dates(px):
    """First trading day of January and July, 2006->2025 (40 tests)."""
    dates = []
    for y in range(FIRST_YEAR, LAST_YEAR + 1):
        for m in (1, 7):
            d = pd.Timestamp(y, m, 1).as_unit("ns")
            loc = px.index.searchsorted(d)
            if loc < len(px.index):
                dates.append(px.index[loc])
    return pd.DatetimeIndex(sorted(set(dates)))


def _members_at(t):
    """S&P 500 PIT members at t (shared helper, #33; same spell rule)."""
    return members_on("sp500", t)


def _slope_picks(px, s):
    """Top-TOP_N steepest 126-trading-day log-slope OLS members at s.

    LABELED DEVIATION (stricter than the article): candidates must have
    valid closes over the full 730-calendar-day walk-forward window plus
    the ROC lead-in, so the level optimizer can run on the same ten
    stocks. The article ranks any member "with a reliable price history".
    """
    members = [t for t in _members_at(s) if t in px.columns]
    if not members:
        return []
    loc = px.index.get_loc(s)
    if loc < SLOPE_WINDOW:
        return []
    need_start = s - pd.Timedelta(days=OPT_CAL_DAYS + 90)
    win = px.iloc[: loc + 1].loc[need_start:s, members]
    win = win.ffill(limit=5)
    ok = win.notna().all()
    cands = [t for t in members if ok[t]]
    if not cands:
        return []
    logp = np.log(px.iloc[loc - SLOPE_WINDOW + 1 : loc + 1][cands].ffill(limit=5))
    if logp.isna().any().any():
        return []
    x = np.arange(SLOPE_WINDOW, dtype=float)
    xc = x - x.mean()
    denom = float((xc**2).sum())
    slopes = (logp.sub(logp.mean()).mul(xc, axis=0).sum() / denom) * 252.0
    return slopes.sort_values(ascending=False).head(TOP_N).index.tolist()


def _simulate_sleeve(close_ext, dates, entry, exit, cash_rets=None):
    """Simulate the timed sleeve on `dates` given extended closes.

    Per-stock state machine: start unheld; buy when 20d ROC crosses
    from below `entry` to above; sell when it crosses from above `exit`
    to below; long only. Each position is a fixed 1/10 of money at
    entry (capped by available cash — never borrows, labeled), drifts
    between trades; CASH earns 0 by default (the article's rule) or the
    daily returns in `cash_rets` (numpy array aligned to `dates`) for
    the `_tbill` twins — the drift renormalization then uses the full
    portfolio return (stocks + cash) and cash compounds at its own
    rate; 0.1% cost on traded notional.

    Returns (port_ret, weights, n_trades, avg_exposure) on `dates`.
    """
    stocks = list(close_ext.columns)
    n_s = len(stocks)
    all_idx = close_ext.index
    start_pos = all_idx.get_loc(dates[0])
    n_d = len(dates)
    close = close_ext.to_numpy(dtype=float)
    rets = np.full_like(close, np.nan)
    rets[1:] = close[1:] / close[:-1] - 1.0
    roc = np.full_like(close, np.nan)
    roc[ROC_WINDOW:] = 100.0 * (close[ROC_WINDOW:] / close[:-ROC_WINDOW] - 1.0)
    # Daily cash returns aligned to `dates` (0 for the article's zero
    # cash; synthetic TBILL for the `_tbill` twins).
    rc = np.zeros(n_d) if cash_rets is None else np.asarray(cash_rets, dtype=float)
    # Event flags on the extended window, then sliced to `dates`.
    buy_f = np.zeros((n_d, n_s), dtype=bool)
    sell_f = np.zeros((n_d, n_s), dtype=bool)
    for j in range(n_s):
        r = roc[:, j]
        ok = np.isfinite(r)
        b = np.nonzero(ok[:-1] & ok[1:] & (r[:-1] < entry) & (r[1:] > entry))[0] + 1
        s = np.nonzero(ok[:-1] & ok[1:] & (r[:-1] > exit) & (r[1:] < exit))[0] + 1
        b = b[(b >= start_pos) & (b < start_pos + n_d)] - start_pos
        s = s[(s >= start_pos) & (s < start_pos + n_d)] - start_pos
        buy_f[b, j] = True
        sell_f[s, j] = True
    r_win = rets[start_pos : start_pos + n_d]
    r_win = np.where(np.isfinite(r_win), r_win, 0.0)
    w = np.zeros(n_s)
    cash = 1.0
    w_rows = np.zeros((n_d, n_s + 1))
    costs = np.zeros(n_d)
    n_trades = 0
    for i in range(n_d):
        if i > 0:
            # Full portfolio return (stocks + cash at its own rate);
            # weights renormalize by it so rows keep summing to 1.
            rp = float(w @ r_win[i]) + cash * rc[i]
            denom = 1.0 + rp
            if denom > 1e-12:
                w = w * (1.0 + r_win[i]) / denom
                cash = cash * (1.0 + rc[i]) / denom
            else:
                w = np.zeros(n_s)
                cash = 0.0
        for j in range(n_s):
            if sell_f[i, j] and w[j] > 0:
                amt = w[j]
                w[j] = 0.0
                cash += amt
                costs[i] += TRADE_COST * amt
                n_trades += 1
        for j in range(n_s):
            if buy_f[i, j] and w[j] == 0.0:
                amt = min(0.1, cash)
                if amt > 0:
                    w[j] = amt
                    cash -= amt
                    costs[i] += TRADE_COST * amt
                    n_trades += 1
        w_rows[i, :n_s] = w
        w_rows[i, n_s] = cash
    # Convention-A: B[i] (post-decision) earns the return i->i+1.
    port_ret = np.zeros(n_d)
    for i in range(1, n_d):
        rr = np.append(r_win[i], rc[i])
        port_ret[i] = float(w_rows[i - 1] @ rr)
    port_ret = port_ret - costs
    weights = pd.DataFrame(w_rows, index=dates, columns=stocks + ["CASH"])
    cost_s = pd.Series(costs, index=dates)
    avg_expo = float(w_rows[:, :n_s].sum(axis=1).mean())
    return (pd.Series(port_ret, index=dates), weights, cost_s, n_trades, avg_expo)


def _choose_levels(px, picks, s, cash_rets=None):
    """Walk-forward: 25-pair grid on the same ten stocks over the 730
    calendar days before s; keep the best-Sharpe pair. `cash_rets`
    (Series indexed by the price panel, or None for the article's zero
    cash) is sliced to the optimizer dates so the `_tbill` twins
    optimize on the same cash economics they trade."""
    if not picks:
        return ENTRY_GRID[0], EXIT_GRID[0]
    opt_start_cal = s - pd.Timedelta(days=OPT_CAL_DAYS)
    ext_start = opt_start_cal - pd.Timedelta(days=90)
    close_ext = px.loc[ext_start : s - pd.Timedelta(days=1), picks]
    close_ext = close_ext.ffill(limit=5)
    dates = close_ext.index[close_ext.index >= opt_start_cal]
    if len(dates) < ROC_WINDOW + 10:
        return ENTRY_GRID[0], EXIT_GRID[0]
    opt_cash = None
    if cash_rets is not None:
        opt_cash = cash_rets.reindex(dates).fillna(0.0).to_numpy()
    best = (ENTRY_GRID[0], EXIT_GRID[0], -np.inf)
    for entry in ENTRY_GRID:
        for exit_ in EXIT_GRID:
            pr, _, _, _, _ = _simulate_sleeve(close_ext, dates, entry, exit_, cash_rets=opt_cash)
            r = pr.to_numpy()
            sd = r.std()
            sh = float(r.mean() / sd * np.sqrt(252)) if sd > 1e-12 else 0.0
            if sh > best[2]:
                best = (entry, exit_, sh)
    return best[0], best[1]


class QuanterLabROCResults:
    def __init__(self, B, X, equity, picks, levels):
        self.B = B
        self.X = X
        self.equity = equity
        self.picks = picks  # {date: {"picks": [...], "levels": (e, x)}}
        self.levels = levels


class QuanterLabROC(Algo):
    """Quanter Lab ROC-timed momentum (Girgin), labeled reconstruction."""

    # PIT-managed universe: run() ignores the runner's panel and loads
    # its own PIT panel + membership history (see DATA_SOURCES).
    PIT_MANAGED_UNIVERSE = True

    def __init__(self, timed: bool = True, mode: str = "qlab_timed", cash: str = "CASH", **kwargs):
        super().__init__(min_history_days=SLOPE_WINDOW + 5, **kwargs)
        self.timed = timed
        self.mode = mode
        self.cash = cash  # "CASH" (article zero) or "TBILL" (earning twin)
        self.config = QLAB_MODE_REGISTRY[mode].copy()
        self.config["tickers"] = dict(self.config["tickers"])
        self.tickers = dict(self.config["tickers"])

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "QuanterLabROC":
        key = mode.lower()
        if key not in QLAB_MODE_REGISTRY:
            raise ValueError(f"Unknown QuanterLab mode: {mode}")
        cfg = QLAB_MODE_REGISTRY[key].copy()
        cfg["tickers"] = dict(cfg["tickers"])  # copy nested dicts too
        kwargs.pop("mode", None)
        return QuanterLabROC(timed=cfg["timed"], mode=key, cash=cfg["cash"], **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> QuanterLabROCResults:
        px = _load_panel()
        sig_dates = _signal_dates(px)
        sig_dates = sig_dates[sig_dates <= VALID_END]
        first_sig = sig_dates[0]
        # Forward test windows: [s_k, s_{k+1}) ; last ends 2025-12-31.
        last_day = px.index[px.index <= VALID_END][-1]
        end_dates = list(sig_dates[1:]) + [last_day]
        daily_idx = px.index[(px.index >= first_sig) & (px.index <= last_day)]
        cols = list(px.columns)
        work_cols = cols + ["CASH"]
        rets_full = px.pct_change(
            fill_method=None
        ).copy()  # copy defragments the wide frame (silences the insert warning)
        # Cash leg: the article's zero cash (default) or the synthetic
        # TBILL return for the `_tbill` twins. X carries the same leg
        # below, so the runner's B.shift(1)*(X-1) credits cash days
        # identically; the zero modes leave X without CASH (the runner
        # synthesizes CASH=1.0), bit-identical to before.
        cash_rets = None
        if self.cash == "TBILL":
            cash_rets = _tbill_daily_rets(px.index)
            rets_full["CASH"] = cash_rets
        else:
            rets_full["CASH"] = 0.0

        cur = pd.Series(0.0, index=work_cols)
        cur["CASH"] = 1.0
        B_rows, picks, levels = [], {}, {}
        sig_costs = {}
        n_tr_all, expo_all = 0, []
        for k, s in enumerate(sig_dates):
            e = end_dates[k]
            if k < len(sig_dates) - 1:
                win_idx = daily_idx[(daily_idx >= s) & (daily_idx < e)]
            else:
                win_idx = daily_idx[(daily_idx >= s) & (daily_idx <= e)]
            if len(win_idx) == 0:
                continue
            sel = _slope_picks(px, s)
            if self.timed:
                entry, exit_ = _choose_levels(px, sel, s, cash_rets=cash_rets)
            else:
                entry = exit_ = None
            picks[str(s.date())] = sel
            levels[str(s.date())] = (entry, exit_) if self.timed else None
            if self.timed and sel:
                ext_start = s - pd.Timedelta(days=90)
                close_ext = px.loc[ext_start:e, sel].ffill(limit=5)
                win_cash = None
                if cash_rets is not None:
                    win_cash = cash_rets.reindex(win_idx).fillna(0.0).to_numpy()
                pr, wgt, cost_s, n_tr, expo = _simulate_sleeve(close_ext, win_idx, entry, exit_, cash_rets=win_cash)
                n_tr_all += n_tr
                expo_all.append(expo)
                for t in win_idx:
                    # Sleeve is self-contained (starts in cash each
                    # period); B[t] = its post-decision weights.
                    row = wgt.loc[t]
                    cur = pd.Series(0.0, index=work_cols)
                    for c in sel:
                        cur[c] = float(row[c])
                    cur["CASH"] = float(row["CASH"])
                    B_rows.append(cur.copy())
                for t, c_ in cost_s.items():
                    if c_:
                        sig_costs[t] = sig_costs.get(t, 0.0) + float(c_)
            else:
                for t in win_idx:
                    r_t = rets_full.loc[t].fillna(0.0)
                    rp = float((cur * r_t).sum())
                    denom = 1.0 + rp
                    cur = cur * (1.0 + r_t) / denom if denom > 1e-12 else pd.Series(0.0, index=work_cols)
                    if t == s:
                        # Full rebalance: sell everything, buy top-10
                        # equal-weight (1/10 each), hold to period end.
                        new_w = pd.Series(0.0, index=work_cols)
                        n = len(sel)
                        if n:
                            new_w[sel] = 1.0 / n
                        else:
                            new_w["CASH"] = 1.0
                        turnover = float((new_w - cur).abs().sum()) / 2.0
                        sig_costs[t] = TRADE_COST * turnover
                        cur = new_w
                    B_rows.append(cur.copy())

        B = pd.DataFrame(B_rows, index=daily_idx, columns=work_cols)
        port_ret = (B.shift(1) * rets_full.loc[daily_idx]).sum(axis=1).fillna(0.0)
        if sig_costs:
            cost_s = pd.Series(sig_costs).reindex(daily_idx, fill_value=0.0)
            port_ret = port_ret - cost_s
        equity = (1.0 + port_ret).cumprod()
        X = 1.0 + px.pct_change(fill_method=None).fillna(0.0)
        if cash_rets is not None:
            # The copy defragments the wide frame (silences the insert
            # warning on the CASH column).
            X = X.copy()
            X["CASH"] = 1.0 + cash_rets
        res = QuanterLabROCResults(B=B, X=X, equity=equity, picks=picks, levels=levels)
        res.n_trades = n_tr_all
        res.avg_exposure = float(np.mean(expo_all)) if expo_all else 0.0
        return res


__all__ = ["QuanterLabROC", "QLAB_MODE_REGISTRY", "MODE_REGISTRY", "QuanterLabROCResults"]

# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series, freq: int = 252):
        eq = eq.dropna()
        yrs = (eq.index[-1] - eq.index[0]).days / 365.25
        cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0) if yrs > 0 else 0.0
        r = eq.pct_change().dropna()
        vol = r.std()
        sharpe = float(r.mean() / vol * np.sqrt(freq)) if vol > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, maxdd

    for _mode in QLAB_MODE_REGISTRY:
        _res = QuanterLabROC.from_registry(_mode).run()
        _eq = _res.equity
        _c, _sh, _dd = _stats(_eq)
        print(
            f"{_mode}: {_eq.index[0].date()}->{_eq.index[-1].date()} "
            f"n_periods={len(_res.picks)} CAGR={_c:.2%} "
            f"Sharpe={_sh:.2f} MaxDD={_dd:.2%}"
        )
        if _mode == "qlab_timed":
            print(f"  timed: n_trades={_res.n_trades} avg_exposure={_res.avg_exposure:.1%}")
    # X = 1 + daily returns, so SPY equity = cumprod of X["SPY"].
    _spy = _res.X["SPY"].cumprod()
    _spy = _spy.reindex(_eq.index).ffill().dropna()
    _c, _sh, _dd = _stats(_spy / _spy.iloc[0])
    print(f"SPY buy-hold (same window): CAGR={_c:.2%} Sharpe={_sh:.2f} MaxDD={_dd:.2%}")
