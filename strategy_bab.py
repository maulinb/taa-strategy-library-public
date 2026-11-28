#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BETTING AGAINST BETA — FRAZZINI & PEDERSEN (2014, JFE).
=======================================================
"Betting Against Beta" (Frazzini & Pedersen, Journal of Financial
Economics 2014): leverage-constrained investors overweight high-beta
assets, depressing their risk-adjusted returns; a portfolio that is
long low-beta assets and short high-beta assets — each leg levered/
de-levered to a beta of 1 — earns a large positive premium (BAB
Sharpe ~0.7 in US stocks, significant across asset classes and
countries).

Implementation here (S&P 500 PIT stocks, monthly rebalance):

  longshort       — paper-style: at each month-end, estimate trailing
                    1y daily beta vs SPY for PIT S&P 500 members; long
                    the LOW-beta decile, short the HIGH-beta decile;
                    weight by cross-sectional rank distance from the
                    median (|z| within each leg); lever the long leg to
                    ex-ante beta 1 and the short leg to ex-ante beta -1
                    (gross = 1/beta_L + 1/beta_S), beta-neutral by
                    construction.
  longonly_lowbeta — long-only: low-beta decile, equal weight.
  longonly_lowvol  — long-only robustness: LOW absolute-volatility
                    decile (trailing 1y daily vol), equal weight.

LEVERAGE ASSUMPTIONS (labeled): the longshort mode runs gross
exposure 1/beta_L* + 1/beta_S* where beta* are Vasicek-shrunk betas
(0.5 * raw + 0.5 * 1.0 — the paper shrinks 0.6/0.4 toward 1, so this
is paper-adjacent, not invented; without it the bottom-decile daily
beta averages 0.29 and hits -0.41, implying absurd 4-133x long-leg
leverage). Typical gross is ~2.0-2.5x. NO
financing cost is charged on the leverage and NO short rebate is
credited — the engine evolves wealth as 1 + sum w_i*(rel_i - 1)
with cash at zero. Average realized gross exposure is reported per
mode in the validation CSV so the leverage is explicit, not hidden.

SOURCE:
  - Paper: Frazzini, A. & Pedersen, L.H. (2014), "Betting Against
    Beta", Journal of Financial Economics 111(1): 1-25.
  - Status: labeled reconstruction (paper: 1968-2012 CRSP universe,
    rank-weighting across ALL stocks, 1y betas with Dimson/3-day
    illiquidity correction, beta-1 leverage both legs; ours: 2015+
    PIT S&P 500, decile selection + rank-weighting WITHIN each leg,
    plain 252d daily beta — no illiquidity correction needed for
    large caps — same beta-1 leverage rule).
  - What we implemented: month-end trailing-252-trading-day beta vs
    SPY (min 200 obs); PIT S&P 500 members with price coverage;
    decile legs; rank-distance weighting within leg; each leg scaled
    to ex-ante |beta| = 1; monthly rebalance; next-OPEN execution;
    2bps half-turnover cost.
  - Deviations from Frazzini & Pedersen (2014):
      * Decile legs (task spec) vs the paper's full-cross-section
        rank weighting — the paper holds ALL stocks with
        sign(z)-weighted positions; we hold only the extreme deciles.
      * S&P 500 large-cap universe (2015+) vs CRSP all-stocks
        (1968-2012); no Dimson correction (large caps are liquid).
      * Vasicek-style beta shrinkage (0.5 toward 1.0) applied ONLY to
        the leverage scaling (ranks use raw betas; shrinkage is
        monotonic so ranks are unchanged). NOTE: shrinkage itself is
        paper-adjacent — Frazzini & Pedersen shrink their betas 0.6/0.4
        toward 1; ours is 0.5/0.5. Without ANY shrinkage, daily-beta
        bottom-decile means run 0.29 average / -0.41 min, implying
        4-133x long-leg leverage. Labeled.
      * No leverage financing cost / no short rebate (engine
        limitation — labeled above and in PAPER-UNIQUE ITEMS).
  - Published numbers we validate against:
      * US-stock BAB: Sharpe ~0.72, significant alpha vs FF3/FF5
        (paper Table I / abstract). Significant in 19 of 20
        developed markets and across asset classes.
      * Our longshort is the same sign of bet; numeric match is not
        expected (different universe/period/decile construction).
  - Validation (measured) 2026-10-11, PIT S&P 500, 2015-11-02 ->
    2026-10-09, monthly rebalance, next-open execution, 2bps
    half-turnover (no financing cost on leverage, no short rebate):
      longshort        -11.88% CAGR / -0.26 Sharpe / -82.44% MaxDD
                       (avg gross 2.35x, TO 3.2x/yr)
      longonly_lowbeta   5.94% / 0.46 / -33.13% (TO 1.3x/yr)
      longonly_lowvol    6.37% / 0.50 / -34.49% (TO 1.4x/yr)
    vs SPY 14.57% / 0.86 / -33.72% over the same window.
    CONTEXT (Oct 2026): an independent replication of the paper's own
    BAB on AQR official factor data 1931-2025 finds BAB Sharpe 0.70
    (vs the paper's 0.78) — the academic factor did NOT die, and the
    paper's beta construction also uses shrinkage toward 1 (0.6/0.4;
    ours 0.5/0.5). Our failure is specific to THIS construction:
    S&P 500 large-cap universe, decile concentration (vs the paper's
    full-cross-section rank weighting), and the 2015-2026
    mega-cap-concentration window. Kept as a documented negative
    result — do NOT promote the longshort mode.

ALGORITHM INTUITION:
  Constrained investors (mutual funds, retail) cannot use leverage,
  so they buy high-beta stocks to get more market exposure — bidding
  up high-beta and leaving low-beta cheap. BAB arbitrages this: buy
  the boring low-beta stocks, short the lottery-like high-beta ones,
  and use leverage (which the constrained crowd can't) to make the
  low-beta leg carry the same market risk as the short leg. The
  premium is compensation for leverage-aversion, not for market risk.

WHEN IT WORKS:
  Calm, trending markets where the leverage-aversion premium accrues
  steadily; quality/low-vol regimes; the long leg's leverage pays when
  low-beta stocks grind upward (2016-2019, 2023-2024 style tapes).

WHEN IT DOESN'T:
  Sharp risk-off deleveraging: the levered long leg (gross ~2x) falls
  hard when low-beta stocks gap down together (Mar-2020: low-beta
  "safe" stocks sold indiscriminately); violent short squeezes in the
  high-beta leg during melt-ups (2020-2021 speculative peak — the
  paper's mechanism in reverse). Funding-stress regimes where the
  unmodeled leverage cost would bite hardest.

PAPER-UNIQUE ITEMS:
  - Beta = trailing-252-trading-day OLS beta of daily returns vs SPY
    (min 200 obs; plain covariance/variance — no Dimson correction,
    OUR documented choice: S&P 500 names are liquid; the paper's
    3-day overlapping correction targets illiquid small caps).
    Choice between the task's 1y/60-day options: 1y (252d) matches
    the paper — labeled.
  - Rank weighting: z_i = rank(beta_i) - (N+1)/2 over the eligible
    cross-section; within each decile leg, weight = |z_i|/sum|z_leg|
    (paper: weight by rank across the full cross-section — our decile
    restriction is the labeled deviation).
  - Leverage: long-leg scale = 1/beta_L*, short-leg scale =
    -1/beta_S* where beta_L*/beta_S* are the legs' weight-averaged
    VASICEK-SHRUNK betas (0.5 * raw + 0.5 * 1.0; the paper shrinks
    0.6/0.4 toward 1 — ours is the same idea, slightly stronger. Raw
    daily bottom-decile betas average 0.29 and reach -0.41, which
    unshrunk would imply 4-133x leverage; shrinkage keeps typical
    gross at ~2.0-2.5x). Ranking uses raw betas (shrinkage is monotonic, so
    ranks are identical). Months with shrunk beta_L* or beta_S*
    <= 0.10 are skipped as a backstop (never binds after shrinkage).
  - Execution: signal at month-end T close -> trade at the OPEN of
    the next trading day (honest next-open, no lookahead). NOTE: this
    file uses a LOCAL fork of stock_pit.execute_next_open because the
    shared engine forces every non-neutral book to net +/-1, which
    would destroy the paper's gross-leverage structure; the fork keeps
    the engine's wealth evolution and per-leg drift renormalization
    but preserves the B_m weights as signaled. Fork is documented
    here and in the function docstring.
  - Long-only modes are plain equal-weight deciles (fully invested).
  - Eligibility: PIT S&P 500 member (data/investable_universe) with
    price coverage and >= 200/252 daily obs; months with < 100
    eligible stocks are skipped (no thin-cross-section months).
  - Costs: 2bps half-turnover (GAMMA); no financing cost on leverage,
    no short rebate (engine semantics — labeled in the header).
  - Ticker roles: dynamic stock universe — MODE_REGISTRY "tickers"
    is {} by the per-algorithm ticker-role convention (no fixed
    tickers); universe is PIT membership, not a ticker list.
  - REFRAMED MODE `longshort_reframed` (our addition, Oct 2026;
    approach B -- regime-gated hedge): the short high-beta leg is taken
    only in defensive regimes (SPY month-end close < 200-day MA, PIT);
    in bull regimes the book runs the paper's levered low-beta long leg
    (1/beta_L*) unhedged, the gated-off short notional sitting in
    implicit cash. Rationale: the drawdown anatomy shows the hedge bled
    through the 2017-2025 mega-cap regime while the levered long leg
    couldn't keep up -- the hedge only pays when high-beta derates
    (2022 was the sole strongly positive year, +15.1%).

DRAWDOWN ANATOMY:
  (From Oct 11, 2026 validation.)
  - longshort MaxDD -82.4% is NOT one crash but a grinding bleed:
    peak 2016-02-11 -> trough 2026-06-22. Only one strongly positive
    year (2022 +15.1%, the high-beta derating); 2020 -26.7%,
    2023 -27.8%, 2025 -27.4%. Worst months: 2026-09 -24.3%
    (violent factor rotation), 2021-02 -16.5% (meme-stock squeeze on
    the high-beta short leg), 2026-04 -15.3%.
  - Mechanism (observed): (1) bull-market bleed — shorting high-beta
    mega-caps through 2017-2025 while the ~1.55x levered low-beta
    long leg couldn't keep up; (2) crash asymmetry — correlations go
    to 1 in selloffs, breaking ex-ante beta neutrality, so the
    levered long leg falls harder than the ~0.6x short leg gains
    (2020: -26.7% for the year despite being "market-neutral"). The
    paper's own model predicts BAB suffers when funding constraints
    tighten and betas compress toward 1 — 2018-Q4/2020-03 fit.
  - longonly legs: MaxDD -33.1% (lowbeta) / -34.5% (lowvol), both
    troughing 2020-03-23. March 2020 alone: -10.3%/-11.4% —
    "defensive" equity failed exactly when needed.
  - Observed vs inferred: depths and dates observed; the 2026-09
    rotation attribution inferred — needs review.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "bab")
  - Strategy-specific: data/bab_validation_20261011.csv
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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stock_pit as sp  # noqa: E402
from stock_pit import GAMMA  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
from investable_universe import members_on  # noqa: E402

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["bab_validation_20261011.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
PRICES = os.path.join(DATA, "taa_prices.csv")

BETA_WINDOW = 252  # 1y of trading days (paper choice; see PAPER-UNIQUE)
MIN_OBS = 200
MIN_ELIGIBLE = 100
MIN_LEG_BETA = 0.10  # leverage guard

MODE_PARAMS = {
    # Paper-style: long low-beta decile / short high-beta decile,
    # rank-weighted within legs, each leg levered to |beta| = 1.
    "longshort": {"hedge": True, "signal": "beta", "tickers": {}},
    # Reframed (our addition, Oct 2026; approach B -- regime-gated
    # hedge): the short high-beta leg is taken only in defensive regimes
    # (SPY month-end close < 200-day MA, PIT); in bull regimes the book
    # runs the paper's levered low-beta long leg unhedged. Rationale:
    # the drawdown anatomy shows the hedge bled through 2017-2025 while
    # the levered long leg couldn't keep up -- the hedge only pays when
    # high-beta derates (e.g. 2022 +15.1%).
    "longshort_reframed": {"hedge": "gated", "signal": "beta", "tickers": {}},
    # Long-only low-beta decile, equal weight.
    "longonly_lowbeta": {"hedge": False, "signal": "beta", "tickers": {}},
    # Long-only low-absolute-vol decile, equal weight (robustness).
    "longonly_lowvol": {"hedge": False, "signal": "vol", "tickers": {}},
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


def execute_next_open_hedged(closes, opens, B_m, gamma=GAMMA, initial_wealth=1.0):
    """Next-open execution WITHOUT the net +/-1 renormalization.

    Fork of stock_pit.execute_next_open. The shared engine forces any
    book with |net| > 1e-9 to net exactly +/-1; the paper's BAB is
    beta-neutral with gross exposure 1/beta_L + 1/beta_S != 1, so that
    normalization would destroy the strategy. Everything else is kept
    identical to the shared engine: signal at month-end T trades at
    the open of the next trading day; the old book earns close_T ->
    open; gamma * half-turnover is charged at the trade; the new book
    earns open -> close; per-leg drift renormalization between trades;
    wealth evolves as 1 + sum w_i*(rel_i - 1) (cash earns zero, no
    short rebate). Leading pre-signal period is trimmed.
    """
    tickers = list(closes.columns)
    n = len(tickers)
    idx = closes.index
    trade_map = {}
    for T, w in B_m.iterrows():
        pos = idx.searchsorted(T, side="right")
        if pos < len(idx):
            trade_map[idx[pos]] = w.values.astype(float)

    def _legs_norm(v, tgt_pos, tgt_neg):
        out = np.zeros(n)
        pmask = v > 0
        nmask = v < 0
        sp_ = v[pmask].sum()
        sn = v[nmask].sum()
        if sp_ > 0 and tgt_pos > 0:
            out[pmask] = v[pmask] / sp_ * tgt_pos
        if sn < 0 and tgt_neg < 0:
            out[nmask] = v[nmask] / sn * tgt_neg
        return out

    P = closes.values
    O = opens.values
    n_days = len(idx)
    b_hat = np.zeros(n)
    cur_tgt = (0.0, 0.0)
    wealth = np.full(n_days, initial_wealth)
    turnover = np.zeros(n_days)
    W = initial_wealth
    for d in range(1, n_days):
        o_rel = np.where(np.isfinite(O[d] / P[d - 1]), O[d] / P[d - 1], 1.0)
        c_rel = np.where(np.isfinite(P[d] / O[d]), P[d] / O[d], 1.0)
        W *= float(b_hat @ o_rel) + (1.0 - b_hat.sum())
        day = idx[d]
        if day in trade_map:
            w = trade_map[day].copy()
            w[~(np.isfinite(O[d]) & np.isfinite(P[d]))] = 0.0
            # NOTE: no net +/-1 renormalization (the fork). B_m weights
            # pass through as signaled; dollar-neutral and levered books
            # keep their gross exposure.
            tgt_pos, tgt_neg = w[w > 0].sum(), w[w < 0].sum()
            b_open = _legs_norm(b_hat * o_rel, tgt_pos, tgt_neg)
            to = np.abs(w - b_open).sum() / 2.0
            turnover[d] = to
            W *= 1.0 - gamma * to
            b_hat = w
            cur_tgt = (tgt_pos, tgt_neg)
        W *= float(b_hat @ c_rel) + (1.0 - b_hat.sum())
        b_hat = _legs_norm(b_hat * c_rel, *cur_tgt)
        wealth[d] = W

    wgross = {d: np.abs(trade_map[d]).sum() for d in trade_map}
    traded = np.array([(idx[d] in wgross and wgross[idx[d]] > 0) for d in range(n_days)])
    first = int(np.argmax(traded)) if traded.any() else 0
    eq = pd.Series(wealth, index=idx).iloc[first:]
    to_s = pd.Series(turnover, index=idx).iloc[first:]
    return eq / eq.iloc[0] * initial_wealth, to_s


# ============================================================
# STRATEGY
# ============================================================
class BettingAgainstBeta(Algo):
    """Frazzini & Pedersen (2014) Betting Against Beta on PIT S&P 500."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "BettingAgainstBeta":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown bab mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        return BettingAgainstBeta(mode=key, **cfg, **kwargs)

    def __init__(
        self,
        mode="longshort",
        hedge=True,
        signal="beta",
        beta_window=BETA_WINDOW,
        min_obs=MIN_OBS,
        min_eligible=MIN_ELIGIBLE,
        tickers=None,
        gamma=GAMMA,
        **kwargs,
    ):
        super().__init__(min_history_months=13, **kwargs)
        self.mode = mode
        # "gated" = regime-gated hedge (reframed mode); otherwise bool.
        self.hedge = hedge if hedge == "gated" else bool(hedge)
        self.signal = signal
        self.beta_window = int(beta_window)
        self.min_obs = int(min_obs)
        self.min_eligible = int(min_eligible)
        self.tickers = tickers or {}
        self.gamma = float(gamma)
        self._diag = {}  # month -> (n_elig, beta_L, beta_S, gross)

    def _monthly_weights(self, months, closes, spy_d):
        tickers = list(closes.columns)
        B = pd.DataFrame(0.0, index=months, columns=tickers)
        spy = spy_d.reindex(closes.index)
        # Regime gate for the reframed mode (PIT: rolling mean is causal).
        # NOTE: compute the MA on the clean trading-day series BEFORE any
        # reindex, so the 200-observation window is 200 trading days.
        spy_ma200 = None
        if self.hedge == "gated":
            clean = spy_d.dropna()
            clean = clean[clean.index.weekday < 5]
            spy_ma200 = clean.rolling(200, min_periods=200).mean()

        for T in months:
            tstr = T.date().isoformat()
            members = [t for t in members_on("sp500", tstr) if t in closes.columns]
            if not members:
                continue
            win = closes.loc[:T].tail(self.beta_window)
            if len(win) < self.min_obs:
                continue
            sub = win[members]
            cnt = sub.notna().sum()
            elig = cnt[cnt >= self.min_obs].index.tolist()
            if len(elig) < self.min_eligible:
                continue
            R = sub[elig].pct_change(fill_method=None)
            m = spy.loc[R.index].pct_change(fill_method=None)
            ok = m.notna().values
            if ok.sum() < self.min_obs:
                continue
            R = R.loc[ok]
            m = m.loc[ok]
            # Drop stocks with any NaN return in the aligned window.
            good = R.notna().all().index[R.notna().all()].tolist()
            if len(good) < self.min_eligible:
                continue
            R = R[good]
            mc = m - m.mean()
            denom = float((mc**2).sum())
            if denom <= 0:
                continue
            Rc = R - R.mean()
            beta = (Rc.T @ mc) / denom
            # Vasicek-style shrinkage toward 1.0 for LEVERAGE SCALING
            # only (ranking below uses raw betas; shrinkage is
            # monotonic so ranks are identical). Raw bottom-decile
            # daily betas average 0.29 and reach -0.41 — unshrunk,
            # that implies 4-133x long-leg leverage.
            beta_s = 0.5 * beta + 0.5
            vol = R.std() * np.sqrt(252.0)

            if self.signal == "beta":
                key = beta.sort_values()  # ascending: low beta first
            else:
                key = vol.sort_values()  # ascending: low vol first
            n = len(key)
            d = max(1, n // 10)  # decile size
            longs = key.index[:d].tolist()
            beta_L_raw = float(beta.loc[longs].mean())
            beta_L = float(beta_s.loc[longs].mean())

            # Reframed gate: hedge only in defensive regimes
            # (SPY < 200d MA at month-end, PIT); in bull regimes run the
            # levered low-beta long leg unhedged.
            hedge_on = self.hedge is True
            if self.hedge == "gated":
                px_t, ma_t = spy.loc[:T].iloc[-1], spy_ma200.loc[:T].iloc[-1]
                hedge_on = bool(pd.notna(ma_t) and px_t < ma_t)

            # Rank-distance weighting within each leg.
            ranks = pd.Series(np.arange(1, n + 1), index=key.index)
            z = (ranks - (n + 1) / 2.0).abs()
            wl = z.loc[longs] / z.loc[longs].sum() / beta_L
            if hedge_on:
                shorts = key.index[-d:].tolist()
                beta_S = float(beta_s.loc[shorts].mean())
                if beta_L <= MIN_LEG_BETA or beta_S <= MIN_LEG_BETA:
                    continue  # leverage guard (backstop; never binds)
                ws = -z.loc[shorts] / z.loc[shorts].sum() / beta_S
                B.loc[T, longs] = wl
                B.loc[T, shorts] = ws
                gross = float(wl.sum() - ws.sum())
                self._diag[T] = (n, beta_L_raw, beta_L, beta_S, gross)
            else:
                if self.hedge == "gated":
                    # Reframed bull regime: paper's levered low-beta long
                    # leg, unhedged. The gated-off short notional sits in
                    # implicit cash.
                    if beta_L <= MIN_LEG_BETA:
                        continue  # leverage guard (backstop; never binds)
                    B.loc[T, longs] = wl
                    gross = float(wl.sum())
                else:
                    B.loc[T, longs] = 1.0 / len(longs)
                    gross = 1.0
                self._diag[T] = (n, beta_L_raw, beta_L, np.nan, gross)
        return B

    def run(self, S=None, n_jobs=1, log_progress=True):
        closes, opens = sp.load_ohlcv()
        months = sp.monthly_index()
        spy_d = pd.read_csv(PRICES, index_col=0, parse_dates=True)["SPY"].dropna()
        spy_d = spy_d[spy_d.index.weekday < 5]
        B_m = self._monthly_weights(months, closes, spy_d)
        if (B_m.abs().sum(axis=1) <= 1e-12).all():
            raise ValueError("No valid BAB signal in sample.")
        eq, to = execute_next_open_hedged(closes, opens, B_m, self.gamma)
        X_d = closes.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_m.reindex(closes.index, method="ffill").fillna(0.0)
        res = AlgoResult(X_d.loc[eq.index], B_d.loc[eq.index])
        res.mode = self.mode
        res.execution = "open"
        res.equity_net = eq
        res.daily_turnover = to
        return res


MODE_REGISTRY = {k: BettingAgainstBeta for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"BettingAgainstBeta": ["longshort", "longshort_reframed", "longonly_lowbeta", "longonly_lowvol"]}


# ============================================================
# VALIDATION
# ============================================================
def main():
    rows = []
    for mode in MODE_PARAMS:
        a = BettingAgainstBeta.from_registry(mode)
        res = a.run()
        eq = res.equity_net
        cagr, sharpe, maxdd, years = sp.metrics(eq)
        to_yr = res.daily_turnover.sum() / years
        assert not res.B.isna().any().any(), "NaN in daily weights!"
        diag = pd.DataFrame.from_dict(
            a._diag, orient="index", columns=["n_elig", "beta_L_raw", "beta_L", "beta_S", "gross"]
        )
        rows.append(
            {
                "mode": mode,
                "CAGR": round(cagr, 4),
                "Sharpe": round(sharpe, 4),
                "MaxDD": round(maxdd, 4),
                "turnover_yr": round(to_yr, 2),
                "years": round(years, 2),
                "avg_n_elig": round(diag["n_elig"].mean(), 1),
                "avg_beta_L_raw": round(diag["beta_L_raw"].mean(), 3),
                "avg_beta_L": round(diag["beta_L"].mean(), 3),
                "avg_beta_S": round(diag["beta_S"].mean(), 3) if diag["beta_S"].notna().any() else "",
                "avg_gross": round(diag["gross"].mean(), 2),
                "start": str(eq.index[0].date()),
                "end": str(eq.index[-1].date()),
            }
        )
        print(
            f"{mode:16s} CAGR {cagr:7.2%}  Sharpe {sharpe:5.2f}  "
            f"MaxDD {maxdd:7.2%}  TO/yr {to_yr:5.1f}x  "
            f"gross {diag['gross'].mean():.2f}x  "
            f"{eq.index[0].date()} -> {eq.index[-1].date()}"
        )
    out = os.path.join(DATA, "bab_validation_20261011.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print("wrote", out)


if __name__ == "__main__":
    main()
