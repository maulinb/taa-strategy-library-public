"""High Quality Momentum (HQM) — multi-timeframe percentile momentum, Qullamaggie-inspired.

SOURCE:
  - Practitioner GitHub repo: luram94/momentum_trader, "High Quality
    Momentum (HQM) stock scanner", created 2026-01-18 (MIT), 62 commits.
    https://github.com/luram94/momentum_trader
  - Strategy inspired by Qullamaggie's quantitative momentum trading
    approach (acknowledged in the repo README).
  - This is a LABELED RECONSTRUCTION / original research: the repo
    publishes complete scan rules and a backtest engine but NO headline
    performance figures (no published CAGR/Sharpe/MaxDD to replicate
    against). Validation here is internal: ours-vs-SPY on the same
    window plus structural sanity checks.

ALGORITHM INTUITION:
  Classic cross-sectional momentum ranks stocks on one return horizon.
  HQM instead demands CONSISTENCY: a stock must rank at/above the 25th
  percentile of the universe on ALL of 1m/3m/6m/1y returns, and the
  composite score is the average of the four percentiles. The bet:
  slow-and-steady multi-horizon strength filters out news-spike
  one-hitters (e.g. FDA approvals) that dominate single-horizon sorts,
  at the cost of dropping genuinely explosive names that fail one
  timeframe. The regime overlay (QQQ vs SMA10/20/50/200) scales exposure
  100/50/0% in Uptrend/Caution/Downtrend.

WHEN IT WORKS / WHEN IT DOESN'T:
  Works when leadership is broad and persistent across horizons
  (established bull-market leaders). Fails in whipsaw/regime flips,
  where the 25th-percentile gate on all four horizons excludes the
  sharpest rebounders (quality filter becomes a straitjacket), and in
  crash months where even 8-stock equal-weight concentration gets
  clocked before the monthly rebalance can rotate. Downtrend
  de-risking to cash avoids deep drawdowns only if the QQQ rule trips
  before the crash — trend rules always lag the first leg.

PAPER-UNIQUE ITEMS:
  - Four-horizon percentile composite (1m/3m/6m/12m returns -> 0-100
    percentile per horizon -> mean), NOT raw-return or z-score ranks.
  - Hard quality gate: minimum 25th percentile in EVERY timeframe
    (a stock at 99th on 1y but 20th on 1m is excluded).
  - Top 8 equal-weight, monthly rebalance (repo app: weekly option;
    we standardize on the library's monthly month-end convention).
  - QQQ-vs-SMA(10,20,50,200) regime exposure ladder as an explicit
    mode, not a scanner-only banner.
  - Cash leg (Nov 20, 2026, library cash principle): the repo's README
    and backtest description say NOTHING about what uninvested cash
    earns — no T-bill, money-market, or zero-yield statement anywhere
    in the captured source — so the cash leg earns the 3-month
    Treasury rate via a synthetic TBILL series from FRED DTB3 (same
    PIT-fixed construction as strategy_ivy.py /
    strategy_kalmantrend.py: monthly DTB3/12 spread geometrically
    across the month's trading days at the prior month-end rate).
    BIL the fund starts 2007-05-30 and would truncate the 1981
    start, so the synthetic series preserves the full window. The
    uninvested remainder is now recorded as an explicit CASH weight
    (1.0 minus stock weights) on EVERY row — previously empty-pick
    months and pre-first-pick base months were all-zero B rows that
    earned 0% by construction and under-charged slippage on cash
    round-trips (turnover counted half the notional). Rows now sum
    to 1.0 from the first signal; slippage on entering/exiting cash
    is charged on the full notional. Measured deltas vs the 0%-cash
    build are in WHERE TO FIND RESULTS.
  - Repo-excluded items (labeled deviations): RSI(14)<70, SMA10-distance
    <=15%, ATR%<10, max-3-per-sector, min-avg-volume 500k are scanner
    UI defaults, not backtest rules, so they are NOT in this build;
    FinViz mid-cap+ universe replaced by PIT S&P 500 membership.
    The README also mentions SPY as a "secondary check" on the regime
    banner; no rule for it is specified anywhere in the README, so no
    SPY check is implemented (labeled omission).

DRAWDOWN ANATOMY (observed on ours, 2000+ window; re-measured 2026-11-20
after the TBILL cash-leg change — MaxDDs unchanged, GFC episodes
shallower for the regime mode, recoveries days earlier):
  hqm_base MaxDD -61.87% (vs SPY -53.54% same window) — concentrated
  8-stock momentum: the quality gate keeps names whose momentum is
  consistent across horizons, which fails exactly when leadership
  inverts (2022-style growth unwind; picks concentrate in the same
  factor cohort, so all 8 fall together). Worst episode: peak
  2007-10-23 -> trough 2009-07-08 -> recovered 2015-03-18 (GFC).
  Second: -46.08%, peak 2026-06-18 -> trough 2026-07-29, not yet
  recovered as of 2026-11-20. hqm_regime cuts the GFC episode to
  -35.66% (peak 2007-10-23 -> trough 2009-07-08 -> recovered
  2013-03-26) but its worst episode is now the same 2026 one,
  -46.08%, at a large CAGR cost (7.87% vs 11.56% on the 2000+
  standalone slice), i.e. the exposure ladder lags: it de-risks AFTER
  the QQQ SMAs flip, missing the first crash leg and the first rebound
  leg. Lesson: the regime ladder is a drawdown dampener, not an alpha
  add. NOTE the 1981-1999 period is mostly cash in our build (taa_prices.csv too sparse for S&P 500
  members pre-2000 to clear the 252d history requirement); the honest
  evaluation window is 2000+.

WHERE TO FIND RESULTS:
  - Runner trial Nov 20, 2026 (Nov-20 panel, 0 omitted): hqm_base
    11.97% CAGR / 0.55 Sharpe / -61.25% MaxDD (1981-01-30 ->
    2026-11-20); hqm_regime 8.85% / 0.59 / -46.05% (same window).
    BEFORE the cash-leg change (same panel): base 14.36% / 0.54 /
    -61.25% (1996-01-31 -> 2026-11-20), regime 5.70% / 0.38 /
    -46.05%. The base window start moved 1996 -> 1981 because cash
    is now a recorded position (CASH = 1.0 from the first signal), so
    the runner no longer trims the 1981-1996 mostly-cash stretch;
    the 1981-1996 stretch now compounds at T-bill rates (~5-6% in
    the 1980s) instead of being dropped. On the honest 2000+ slice
    the move is small for base (+0.02pp) and +0.85pp for regime.
  - Standalone (with slippage), full window 1981-01-30 -> 2026-11-20:
    hqm_base 11.30% / 0.59 / -61.87%; hqm_regime 8.31% / 0.59 /
    -46.08%; SPY 7.56% / 0.54 / -53.54%. 2000+ slice: base 11.56% /
    0.53 / -61.87%; regime 7.87% / 0.48 / -46.08%. Supersedes the
    pre-change standalone figures (full window 8.73% / 0.48 /
    -61.87% base, 5.14% / 0.40 / -46.08% regime; 2000+ 11.54% /
    0.53 base, 7.02% / 0.44 regime — Nov-10 panel). Cash shares:
    mean CASH weight 32.6% base (3,890 full-cash days, mostly
    pre-1996) and 58.0% regime; synthetic TBILL averaged 3.90%/yr
    over 1981-2026. Costs: 0.1% one-way slippage modeled. Verdict:
    PARTIAL/STRUCTURAL — beats SPY on CAGR and Sharpe (base mode)
    with deeper drawdown; no published source target exists.
  - Findings: hidden_files/research_lane_community_2026-10-23.md.
  - Spec: docs/specs/strategy_hqm.md.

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
# leg (Nov 20, 2026 — see PAPER-UNIQUE ITEMS).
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
# SYNTHETIC T-BILL CASH LEG (Nov 20, 2026 — library cash principle)
# ============================================================
# Same PIT-fixed construction as strategy_ivy.py /
# strategy_kalmantrend.py: monthly simple return = (DTB3 annualized
# %) / 12, spread evenly (geometric) across the month's trading days,
# accruing at the rate observed at the end of month m-1 — the rate
# actually known when month m begins. BIL the fund starts 2007-05-30
# and would truncate the 1981 start, so the synthetic series preserves
# the full window. Fails loudly if the FRED series is missing — never
# silently degrades to zero-yield cash.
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


# Lookbacks in trading days for the four HQM horizons.
HORIZONS = {"r1m": 21, "r3m": 63, "r6m": 126, "r1y": 252}
MIN_PCT = 25.0  # quality gate: >=25th percentile in EVERY horizon
TOP_N = 8  # equal-weight holdings
SLIPPAGE = 0.001  # repo backtest default: 0.1% slippage, 0 commission


# ============================================================
# HQM MODE REGISTRY
# ============================================================
HQM_MODE_REGISTRY = {
    "hqm_base": {
        "label": "HQM top-8 multi-timeframe momentum, monthly (no regime filter)",
        "top_n": TOP_N,
        "regime": False,
        "tickers": {},  # universe is the PIT S&P 500 panel, not fixed tickers
    },
    "hqm_regime": {
        "label": "HQM top-8 + QQQ-vs-SMA(10/20/50/200) exposure ladder (Uptrend 100% / Caution 50% / Downtrend cash)",
        "top_n": TOP_N,
        "regime": True,
        "tickers": {},
    },
}
MODE_REGISTRY = HQM_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"HQMMomentum": ["hqm_base", "hqm_regime"]}


def _load_pit_panel():
    """PIT price panel: taa_prices.csv (1980+), trading days only.
    Datetime keys normalized to datetime64[ns] on both sides (repo
    convention).

    NOTE: no sp500_ohlcv fill is applied (that cache is a (field, ticker)
    MultiIndex panel); taa_prices.csv alone is the PIT price panel, and
    candidates must have valid prices at the lag points anyway."""
    taa_path = ensure_cache("taa_prices.csv")
    px = pd.read_csv(taa_path, index_col=0, parse_dates=True)
    px.index = pd.to_datetime(px.index).tz_localize(None).as_unit("ns")
    px = px[~px.index.duplicated(keep="first")].sort_index()
    # NOTE: no sp500_ohlcv fill here (that cache is a (field,ticker)
    # MultiIndex panel; taa_prices.csv alone is the PIT price panel used
    # by the membership filter below, and candidates must have a full
    # 252-trading-day history in it anyway).
    # Trading-day calendar only.
    px = px[px.index.dayofweek < 5]
    return px


def _signal_dates(px: pd.DataFrame) -> pd.DatetimeIndex:
    """Month-end signals: the LAST TRADING DAY of each month (§2.2).

    Fixed 2026-11-14 (forensic audit batch 2): the old code kept only
    calendar month-end dates that are themselves trading days, so any
    month whose month-end fell on a weekend/holiday got NO signal that
    month (~30% of months in 2016-2026) and the prior picks were held an
    extra month. Every month now rebalances on its last trading day.
    """
    px_index = px.index
    # Drop partial-pull rows WITHOUT penalizing early years when the panel
    # itself was sparser: keep a row only if its valid-column count is at
    # least half of the trailing-252-day maximum. The guard is applied
    # BEFORE the month-end pick, so the signal is the last RELIABLE
    # trading day of the month: a sparse month-end row (market holiday,
    # partial pull) falls back to the previous reliable trading day
    # instead of skipping the month.
    vcount = px.notna().sum(axis=1)
    vmax = vcount.rolling(252, min_periods=1).max()
    dense = px_index[vcount >= 0.5 * vmax]
    sig = dense.to_series().groupby(dense.to_period("M")).tail(1).index
    return pd.DatetimeIndex(sorted(sig))


def _candidates_at(px, t):
    """S&P 500 PIT members at t that have prices in the panel.

    Shared helper (data.investable_universe.members_on) replaces the
    local CSV filter (#33); same spell rule, same (sorted) order.
    """
    return [x for x in members_on("sp500", t) if x in px.columns]


def _hqm_picks(px, signal_date, candidates):
    """Return the HQM top-N tickers at a month-end signal date.

    Percentile (0-100) of each stock within `candidates` on 21/63/126/252
    trading-day returns; drop any stock below the 25th percentile on ANY
    horizon; score = mean percentile; take the top N.

    Only the five price points the returns need (t, t-21, t-63, t-126,
    t-252) must be valid — scattered single-day NaN gaps elsewhere in the
    window do not disqualify a stock.
    """
    loc = px.index.get_loc(signal_date)
    if loc < HORIZONS["r1y"] + 1:
        return []

    # Positional lag arithmetic can land on an all-NaN market-holiday row
    # (e.g. 2026-07-03, July 4th observed). Take the last valid close at
    # or before the lag point, looking back at most 5 trading days —
    # PIT-clean (all data <= the lag date, hence known at the signal).
    def _price_at(back: int) -> pd.Series:
        w = px.iloc[max(0, loc - back - 5) : loc - back + 1][candidates]
        return w.ffill().iloc[-1]

    p_now = _price_at(0)
    rets = {}
    for k, lag in HORIZONS.items():
        p_then = _price_at(lag)
        r = p_now / p_then - 1.0
        r = r[np.isfinite(r)]
        rets[k] = r
    ret_df = pd.DataFrame(rets).dropna()
    if ret_df.empty:
        return []
    pct = ret_df.rank(pct=True) * 100.0
    qual = pct[pct.min(axis=1) >= MIN_PCT]
    if qual.empty:
        return []
    score = qual.mean(axis=1)
    return score.sort_values(ascending=False).head(TOP_N).index.tolist()


def _regime_exposure(qqq: pd.Series, t) -> float:
    """QQQ-vs-SMA(10/20/50/200) exposure ladder.

    LABELED INTERPRETATION: the repo publishes only the banner concept
    (Uptrend full size / Caution reduced / Downtrend no new longs), not
    the exact mapping. Uptrend = close above ALL four SMAs -> 1.0;
    Downtrend = close below ALL four -> 0.0; else Caution -> 0.5.
    """
    loc = qqq.index.get_loc(t)
    if loc < 200:
        return 1.0
    c = qqq.iloc[loc]
    sma10 = qqq.iloc[loc - 9 : loc + 1].mean()
    sma20 = qqq.iloc[loc - 19 : loc + 1].mean()
    sma50 = qqq.iloc[loc - 49 : loc + 1].mean()
    sma200 = qqq.iloc[loc - 199 : loc + 1].mean()
    smas = (sma10, sma20, sma50, sma200)
    if all(c > s for s in smas):
        return 1.0
    if all(c < s for s in smas):
        return 0.0
    return 0.5


class HQMMomentumResults:
    def __init__(self, B, X, equity, picks, equity_cash=None):
        self.B = B
        self.X = X
        self.equity = equity
        self.picks = picks
        self.equity_cash = equity_cash  # all-cash reference for regime mode


class HQMMomentum(Algo):
    """High Quality Momentum (HQM), luram94/momentum_trader (2026),
    labeled reconstruction."""

    # PIT-managed universe: run() ignores the runner's panel and loads
    # its own PIT panel + membership history (see DATA_SOURCES).
    PIT_MANAGED_UNIVERSE = True

    def __init__(self, top_n: int = TOP_N, regime: bool = False, mode: str = "hqm_base", **kwargs):
        super().__init__(min_history_days=HORIZONS["r1y"] + 5, **kwargs)
        self.top_n = top_n
        self.regime = regime
        self.mode = mode
        self.config = HQM_MODE_REGISTRY[mode].copy()
        self.config["tickers"] = dict(self.config["tickers"])
        self.tickers = dict(self.config["tickers"])

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "HQMMomentum":
        key = mode.lower()
        if key not in HQM_MODE_REGISTRY:
            raise ValueError(f"Unknown HQM mode: {mode}")
        cfg = HQM_MODE_REGISTRY[key].copy()
        cfg["tickers"] = dict(cfg["tickers"])  # copy nested dicts too
        kwargs.pop("mode", None)
        return HQMMomentum(top_n=cfg["top_n"], regime=cfg["regime"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> HQMMomentumResults:
        px = _load_pit_panel()
        cols = px.columns
        # fill_method=None: no forward-fill across NaN gaps (leading NaNs
        # are IPO gaps; padded returns would fabricate history).
        rets = px.pct_change(fill_method=None)
        sig_dates = _signal_dates(px)
        sig_dates = sig_dates[sig_dates >= px.index[HORIZONS["r1y"] + 5]]
        first_sig = sig_dates[0]
        daily_idx = px.index[px.index >= first_sig]
        sig_set = set(sig_dates)

        qqq = px["QQQ"] if "QQQ" in px.columns else None

        # Weights: Convention-A daily post-decision series; B[t] earns
        # the return from t to t+1, so B.shift(1) x rets reproduces equity.
        # "CASH" column holds the uninvested remainder (1.0 minus stock
        # weights) and earns the synthetic TBILL return (Nov 20, 2026 —
        # see PAPER-UNIQUE ITEMS). Fails loudly if DTB3 is missing.
        tbill_px = _synthetic_tbill_prices(px.index, _load_dtb3())
        tbill_rets = tbill_px.pct_change(fill_method=None).fillna(0.0)
        work_cols = list(cols) + ["CASH"]
        rets_full = rets.copy()
        rets_full["CASH"] = tbill_rets

        cur = pd.Series(0.0, index=work_cols)
        B_rows, picks, costs = [], {}, {}
        for t in daily_idx:
            r_t = rets_full.loc[t].fillna(0.0)
            rp = float((cur * r_t).sum())
            denom = 1.0 + rp
            cur = cur * (1.0 + r_t) / denom if denom > 1e-12 else pd.Series(0.0, index=work_cols)
            if t in sig_set:
                cands = _candidates_at(px, t)
                sel = _hqm_picks(px, t, cands)[: self.top_n]
                picks[str(t.date())] = sel
                new_w = pd.Series(0.0, index=work_cols)
                n = len(sel)
                expo = 1.0
                if self.regime and qqq is not None:
                    expo = _regime_exposure(qqq, t)
                if n:
                    new_w[sel] = expo / n
                # The uninvested remainder is recorded as an explicit
                # CASH weight (1.0 when no picks, 1.0 - expo otherwise),
                # so the TBILL return attaches on every cash day. (Before
                # Nov 20, 2026 this was max(0, 1.0 - expo): empty-pick
                # months and pre-first-pick base months were all-zero B
                # rows earning 0% and under-charging cash-round-trip
                # slippage by half.)
                new_w["CASH"] = max(0.0, 1.0 - float(new_w[sel].sum()))
                # Slippage on traded notional vs post-drift weights.
                turnover = float((new_w - cur).abs().sum()) / 2.0
                costs[str(t.date())] = turnover
                cur = new_w
            B_rows.append(cur.copy())

        B = pd.DataFrame(B_rows, index=daily_idx, columns=work_cols)
        port_ret = (B.shift(1) * rets_full.loc[daily_idx]).sum(axis=1).fillna(0.0)
        # Apply modeled slippage at signal dates.
        cost_s = pd.Series(costs).reindex(pd.Index([str(d.date()) for d in daily_idx]), fill_value=0.0)
        cost_s.index = daily_idx
        port_ret = port_ret - SLIPPAGE * cost_s
        equity = (1.0 + port_ret).cumprod()
        X = 1.0 + rets.fillna(0.0)
        # CASH earns the synthetic TBILL return (same series as the
        # standalone path above), so the runner's B.shift(1)*(X-1)
        # recomputation credits cash days identically. The copy
        # defragments the wide frame (silences the insert warning).
        X = X.copy()
        X["CASH"] = 1.0 + tbill_rets
        return HQMMomentumResults(B=B, X=X, equity=equity, picks=picks)


__all__ = ["HQMMomentum", "HQM_MODE_REGISTRY", "MODE_REGISTRY", "HQMMomentumResults"]

# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series, freq: int = 252):
        eq = eq.dropna()
        yrs = (eq.index[-1] - eq.index[0]).days / 365.25
        cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0) if yrs > 0 else 0.0
        r = eq.pct_change().dropna()
        vol = r.std()
        sharpe = float(r.mean() / vol * np.sqrt(freq)) if vol > 0 else 0.0
        dd = r[r < 0]
        downside = dd.std()
        sortino = float(r.mean() / downside * np.sqrt(freq)) if downside > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, sortino, maxdd

    for _mode in HQM_MODE_REGISTRY:
        _res = HQMMomentum.from_registry(_mode).run()
        _eq = _res.equity
        _c, _sh, _so, _dd = _stats(_eq)
        _n_reb = len(_res.picks)
        print(
            f"{_mode}: {_eq.index[0].date()}->{_eq.index[-1].date()} "
            f"n_reb={_n_reb} CAGR={_c:.2%} Sharpe={_sh:.2f} "
            f"Sortino={_so:.2f} MaxDD={_dd:.2%}"
        )
    # SPY buy-hold: X holds price RELATIVES (1 + daily return), so the
    # buy-hold equity is their cumprod — NOT pct_change of the relatives
    # (fixed 2026-11-14: the old formula cumprodded day-to-day changes of
    # the relatives and printed a ~flat SPY).
    _spy = _res.X["SPY"].cumprod()
    _spy = _spy.reindex(_eq.index).ffill()
    _c, _sh, _so, _dd = _stats(_spy / _spy.iloc[0])
    print(f"SPY buy-hold (same window): CAGR={_c:.2%} Sharpe={_sh:.2f} Sortino={_so:.2f} MaxDD={_dd:.2%}")
