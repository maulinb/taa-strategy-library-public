#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
STOP-LOSS MOMENTUM — Sadaqat, Butt & Demirer (2026), SSRN 7511970.

Conventional Jegadeesh-Titman momentum (quintile sort on cumulative
returns over months t-12 to t-2, winner-minus-loser, monthly rebalance)
plus a Han, Zhou & Zhu (2016) stop-loss rule: a winner is sold once its
within-month cumulative return falls below -15% vs its formation price;
a loser is covered once its within-month cumulative return rises above
+15%. Losses are capped at +/-15% per position; upside is unlimited
(held to month-end). The paper applies the rule to five Asian markets
where conventional momentum is weak or absent, and finds the stop
turns a dead strategy into a strongly profitable, positively skewed one.

SOURCE:
  - Paper: Mohsin Sadaqat, Hilal Anwar Butt & Riza Demirer (2026),
    "Risk Mitigation of Momentum Strategy Using Stop-Loss Rules",
    SSRN 7511970, posted Sep 23, 2026, 32 pp. Preprint — NOT peer
    reviewed. Full text read: docs/literature/
    sadaqat_stoploss_momentum_2026/ssrn-7511970.pdf; summary at
    docs/literature/sadaqat_stoploss_momentum_2026/source.md.
  - Rule origin: the stop-loss rule is Han, Zhou & Zhu (2016),
    "Taming Momentum Crashes: A Simple Stop-Loss Strategy" — this
    paper applies it to Asian markets. No Han-Zhou-Zhu stop-loss
    momentum strategy exists in the library (dedup checked Oct 24,
    2026; only incidental stop-loss mentions, e.g. strategy_xsmom.py
    20% short stop is the library's own construction).
  - Replication status: LABELED US-PIT ADAPTATION (S&P 500 large
    caps, 2016-2026), NOT a replication of the Asian numbers. The
    paper's figures are Taiwan/Asian-market figures; this build tests
    whether the stop-loss MECHANISM transfers to a US large-cap panel
    where conventional momentum is alive but crash-prone. Validate
    directionally: SL vs plain control on the SAME US panel (mean,
    Sharpe, worst-month/MaxDD, stop-execution rates vs the paper's
    9.72% winners / 10.61% losers).
  - What was implemented: quintile sorts on cumulative price returns
    over months t-12 to t-2 (11 months, most recent month skipped),
    winner-minus-loser, monthly rebalance, EQUAL weight (paper
    baseline; VW in the paper's Appendix A2, inferences unchanged).
    Stop-loss thresholds 15% (paper rule), 20% and 30% (paper
    robustness, Table A1). Stops checked on DAILY closes within the
    holding month vs the formation (month-end) price — the paper says
    "at any point in a month" (fn. 2: implementing the rule requires
    within-month price data); daily closes are the finest resolution
    in this panel, labeled. A stopped position realises exactly
    -theta (winner stock) / +theta (loser stock) — the paper's "losses are
    limited to +/-15%" reading, i.e. the stop is executed AT the
    threshold, not at the breaching close; the short leg's P&L is the
    negative of the loser stock return, so a stopped loser costs the
    short -theta. Stopped-out proceeds sit
    in CASH at 0% for the remainder of the month (see deviation D6).
  - Deviations: (D1) Universe is S&P 500 point-in-time members
    (paper: Taiwan/China/Indonesia/Malaysia/South Korea, 674-4,583
    firms, Jan 1992-Jul 2022). (D2) Price returns, not total returns
    (the panel has no dividends). (D3) Window Feb 2016-Sep 2026
    (panel starts Jan 2015; first formation needs 12 month-ends).
    (D4) Stops checked on daily CLOSES, not intraday prices — a
    stock that breaches intraday but closes back inside the threshold
    is NOT stopped here; the paper's "at any point" is intraday in
    principle. (D5) Positions formed at month-end CLOSE; the holding
    month's return is measured close-to-close from that formation
    close (no next-open lag — the paper computes payoffs from
    month-end prices, so this matches the paper's execution
    convention). (D6) STOPPED-OUT PROCEEDS: the paper does NOT state
    how they are treated — no cash, T-bill or reinvestment rule is
    given anywhere in the text (§2.2.4, Eqs. 7-8, fn. 2 all silent).
    This build uses CASH at 0% for the remainder of the month and
    labels that choice plainly; a T-bill yield would add at most a
    few bp/month and cannot drive the verdict. (D7) Costs: the paper
    reports gross returns; this build reports gross AND net of 0.1%
    one-way slippage applied to actual monthly turnover
    (sum |w_t - w_{t-1}| across legs). (D8) Long-only mode is an
    addition, not in the paper (winners-only, 15% stop — the
    investable, no-shorting variant).
  - SIBLING BUILD (2026-10-27 deep hunt): sandbox_strategy_stoplossmom.py
    implements the SAME paper with the SAME trigger logic but a
    different exit price — a stopped position exits at the
    trigger-day CLOSE (gap-through: the realised loss can exceed
    theta). Trigger rates agree to 0.1pp (6.46%/13.32% here vs
    6.49%/13.42% there; the 0.03pp gap is the one-month window
    shift), but the verdict flips: +0.46%/mo here vs -0.10%/mo
    there. The entire difference is the fill: this build follows
    the paper's stated "prevents losses greater than the threshold"
    construction (§2.2.4), which assumes the stop order fills AT the
    threshold — not executable from daily closes without intraday
    data. Read the pair together — the stop-loss edge on US large
    caps is execution-assumption-dependent.
  - Validation (paper, Taiwan, Jan 1992-Jul 2022, EW, monthly,
    Table 1 — CORRECTED against the brief: the brief's "conventional
    +0.5%/mo, t=1.80, skew -0.900, Sharpe 0.062" is the SIGN-based
    row of Table 1, not the conventional row):
      conventional WML +0.3%/mo (t=0.94), skew -0.818, Sharpe 0.049;
      SL WML +2.8%/mo (t=11.29), skew +0.976, Sharpe 0.591;
      SL legs W +1.7%/mo (t=4.30), L -1.1%/mo (t=-3.16);
      SL FF3 alpha +3.0%/mo (t=11.19), conventional alpha +0.7%
      (t=2.96). Robustness (Table A1, Jan 1992-May 2022): 20%
      threshold WML +2.0%/mo (t=7.81), Sharpe 0.409; 30% threshold
      WML +1.2%/mo (t=4.33), Sharpe 0.226. Other four markets: SL
      3.2%-5.3%/mo vs best alternative <=1.1%/mo. Average of the ten
      largest monthly crashes (Table 3): conventional -19.3%, SL
      -6.8%. Stop orders trigger for 9.72% of winner and 10.61% of
      loser positions.

ALGORITHM INTUITION:
  Momentum crashes are not slow bleeds — they are violent,
  concentrated reversals in which yesterday's losers rip upward and
  yesterday's winners collapse, often in a single month (Daniel &
  Moskowitz). A plain momentum portfolio holds both legs passively
  through the crash and eats the full move. A stop-loss changes the
  payoff shape at the position level: each leg's loss is truncated
  at the threshold while its gain is left open, so the portfolio's
  left tail is cut off leg by leg instead of only at the portfolio
  level. The bet is that momentum's edge lives in the ordinary
  months (winners keep winning, losers keep falling) while its
  damage lives in a few crash months — and that a mechanical,
  pre-committed exit rule, applied symmetrically to both legs,
  removes more crash damage than it costs in whipsawed exits.
  Because the rule fires on only ~10% of positions, it adds little
  turnover to the monthly rebalance the strategy already requires.

WHEN IT WORKS:
  The paper's mechanism is regime-conditional: it works when
  momentum crashes are large, sudden, and concentrated — sharp
  V-reversals after bear markets, high-volatility months (the paper's
  Table 4: SL stays positive in the highest market-volatility
  quintile where alternatives earn negative or near-zero returns).
  It also works when the underlying momentum sort has any edge at
  all: the stop cannot create a winner leg, it can only stop a
  winner leg from giving its gains back. In the paper's Asian
  markets the underlying momentum was weak/absent and the stop
  still produced +2.8%/mo — the crash-truncation itself was the
  alpha, because the loser leg's crash losses were being cut.

WHEN IT DOESN'T:
  In a grinding, low-volatility market where no position ever moves
  15% in a month, the stop never fires and the SL portfolio IS the
  conventional portfolio — the rule adds nothing and costs nothing.
  In a whipsaw market (sharp down then sharp up within the same
  month) the stop fires, locks in a -15% loss, and the stock then
  recovers to month-end — the rule pays the threshold and misses the
  recovery. With a 15% threshold on S&P 500 large caps, single-month
  moves of that size are rare outside crises, so the trigger rate
  is the tell: if it is far below the paper's ~10%, the mechanism
  is mostly dormant on this panel. The rule also cannot help a
  momentum sort with no edge: truncating losses on a zero-mean
  spread still leaves a zero-mean spread minus whipsaw costs.

PAPER-UNIQUE ITEMS:
  - Formation: cumulative returns over months t-12 to t-2 (11
    months, most recent month skipped), quintile sorts, WML.
  - Stop-loss (paper §2.2.4, Eqs. 7-8): 15% threshold on BOTH legs,
    checked on within-month cumulative return vs formation price;
    winners sold if cumulative return < -15%; losers covered if
    cumulative return > +15%; losses capped at +/-15%; upside
    unlimited to month-end. Footnote 2: the rule requires
    within-month price data.
  - Robustness thresholds 20% and 30% (Table A1); value weighting
    (Table A2) — inferences unchanged in the paper.
  - Headlines (Taiwan, EW): SL WML +2.8%/mo, t=11.29, skew +0.976,
    Sharpe 0.591; conventional +0.3%/mo, t=0.94, skew -0.818,
    Sharpe 0.049; SL triggers 9.72% winners / 10.61% losers;
    avg of 10 worst months -6.8% (SL) vs -19.3% (conventional).
  - Sample: five Asian markets, monthly LSEG data Jan 1992-Jul 2022.

DRAWDOWN ANATOMY (this build — observed on S&P 500 PIT Feb 2016-Sep
2026, N=128 months; see main() output for figures):
  - Nov 2020 momentum crash (post-vaccine reopening rotation — the
    textbook crash month on this panel): plain control -17.08%, SL15
    -5.45%. The stop's single biggest win: losers ripped upward and
    were covered at +15% instead of riding the full reversal; the
    same month is also the control's worst month of the whole sample.
    In the 3 months where plain lost more than -10%, SL15 averaged
    -8.06% — a real but partial cut, not the paper's -19.3% -> -6.8%.
  - Grinding drawdown, peak Mar 2020 -> trough Jan 2022, MaxDD
    -28.82% (SL15) vs -34.96% (plain, trough Jan 2023). No single
    crash month: the SL portfolio bled slowly for almost two years
    because few positions ever moved 15% in a single month, so the
    stops rarely fired and the portfolio was effectively the plain
    portfolio. Stops truncate crash months; they do not fix a
    spread with no edge.
  - Whipsaw cost, Sep 2019: SL15 -8.97% vs plain -7.47% — the stop
    fired (losers covered / winners sold at the threshold) and the
    month then went the momentum portfolio's way; the rule paid the
    threshold and missed the recovery. Same signature in the SL
    portfolio's own worst month, Jun 2020 (-11.10%), which is not
    among the control's worst months.
  Lesson: judge the stop on the SL-vs-control gap on the SAME
  panel (mean, Sharpe, worst-month/MaxDD, trigger rates), not on
  the paper's Asian levels — the US panel's conventional momentum
  is alive, its crash months are fewer, and a 15% monthly threshold
  fires far less often on large caps than on the paper's small,
  volatile Asian names.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved).
  - Strategy-specific: run `python3 research/sandbox/sandbox_strategy_slmom.py`
    (per-mode mean monthly spread / CAGR / Sharpe / MaxDD / worst
    month / avg-10-worst / stop trigger rates, gross and net).
  - Spec: docs/specs/slmom.md.
  - Literature: docs/literature/sadaqat_stoploss_momentum_2026/
    (ssrn-7511970.pdf, 32 pp.; source.md).
  - Data: data/sp500_ohlcv.parquet via ensure_cache (daily OHLCV
    2015-01-02–2026-10-09, 786 tickers) + PIT membership via
    data.investable_universe.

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

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402
from data.investable_universe import members_on  # noqa: E402

COST_ONE_WAY = 0.001  # 0.1% one-way slippage, applied to turnover

MODE_REGISTRY = {
    "slmom_plain_ew": {"label": "12-2 quintile LS, EW, NO stop (control)", "theta": None, "long_only": False},
    "slmom_15_ew": {"label": "12-2 quintile LS, EW, 15% stop (paper rule)", "theta": 0.15, "long_only": False},
    "slmom_20_ew": {"label": "12-2 quintile LS, EW, 20% stop (paper robustness)", "theta": 0.20, "long_only": False},
    "slmom_30_ew": {"label": "12-2 quintile LS, EW, 30% stop (paper robustness)", "theta": 0.30, "long_only": False},
    "slmom_longonly_15": {"label": "Winners-only, EW, 15% stop (investable)", "theta": 0.15, "long_only": True},
    "slmom_longonly_15_stopmarket": {"label": "Winners-only, EW, 15% gap-aware stop-market", "theta": 0.15, "long_only": True, "fill_model": "stop_market"},
}

_CACHE = {}


def _load():
    """Daily OHLC + month-end close panel. Drops a trailing PARTIAL month:
    resample('ME').last() labels the Oct-2026 bin 2026-10-31 although
    daily data end 2026-10-09, so a holding month whose last trading
    day falls before the 25th is incomplete and is excluded."""
    if "panels" in _CACHE:
        return _CACHE["panels"]
    raw = pd.read_parquet(ensure_cache("sp500_ohlcv.parquet")).sort_index()
    cols = [str(c).replace(".", "-") for c in raw["Close"].columns]
    panels = {}
    for field in ("Open", "High", "Low", "Close"):
        panel = raw[field].copy()
        panel.columns = cols
        panel.index = pd.DatetimeIndex(pd.to_datetime(panel.index))
        panels[field.lower()] = panel
    close = panels["close"]
    me = close.resample("ME").last()
    me.index = pd.DatetimeIndex(me.index.normalize())
    # drop trailing partial month(s): last trading day before the 25th
    while len(me) > 0:
        last_me = me.index[-1]
        month_daily = close.loc[last_me.replace(day=1) : last_me]
        if len(month_daily) == 0 or month_daily.index[-1].day < 25:
            me = me.iloc[:-1]
        else:
            break
    _CACHE["panels"] = (panels["open"], panels["high"], panels["low"], close, me)
    return _CACHE["panels"]


def _formation_signal(me, f):
    """Cumulative 11-month return over months f-11..f-1 (t-12 to t-2
    for holding month f+1): me[f-1] / me[f-12] - 1. Requires both
    month-end closes present."""
    if f < 12:
        return pd.Series(dtype=float)
    return me.iloc[f - 1] / me.iloc[f - 12] - 1


def stop_market_fill(stop_price, open_price, is_sell):
    """Daily OHLC stop-market fill: gap-through fills at the open, otherwise at stop."""
    if not np.isfinite(stop_price) or stop_price <= 0:
        raise ValueError("stop_price must be finite and positive")
    if not np.isfinite(open_price) or open_price <= 0:
        return float(stop_price)
    return float(min(stop_price, open_price) if is_sell else max(stop_price, open_price))


def _leg_realised(open_px, high_px, low_px, close, me, f, tickers, theta, is_winner, fill_model="threshold"):
    """Realised holding-month return per ticker in a leg.

    Formation price = close at month-end f. Daily closes in holding
    month f+1 are checked in order; the first close breaching the
    threshold stops the position at exactly +/-theta (paper: losses
    capped at +/-theta — stop executed AT the threshold). Otherwise
    the position is held to the last available close in the month.
    Stopped-out proceeds earn 0% (cash) for the rest of the month
    (paper silent — see SOURCE D6). Returns (realised Series,
    n_triggered, n_total)."""
    t0 = me.index[f]
    t1 = me.index[f + 1]
    daily = close.loc[t0 + pd.Timedelta(days=1) : t1]
    if len(daily) == 0:
        return pd.Series(dtype=float), 0, 0
    px0 = me.iloc[f]
    out = {}
    n_trig = 0
    for tk in tickers:
        if tk not in daily.columns or pd.isna(px0.get(tk, np.nan)) or px0[tk] <= 0:
            continue
        s = daily[tk].dropna()
        if len(s) == 0:
            continue
        cum = s / px0[tk] - 1.0
        if theta is None:
            out[tk] = float(cum.iloc[-1])
            continue
        if fill_model == "stop_market":
            # Intraday stop-market approximation: trigger on Low/High;
            # fill at stop unless the opening gap has passed the stop.
            opens = open_px.loc[s.index, tk]
            if is_winner:
                stop = px0[tk] * (1.0 - theta)
                hit_dates = low_px.loc[s.index, tk].dropna().index
                hit_dates = hit_dates[low_px.loc[hit_dates, tk] <= stop]
                if len(hit_dates):
                    day = hit_dates[0]
                    op = opens.get(day, np.nan)
                    fill = stop_market_fill(stop, op, is_sell=True)
                    out[tk] = float(fill / px0[tk] - 1.0)
                    n_trig += 1
                else:
                    out[tk] = float(cum.iloc[-1])
            else:
                stop = px0[tk] * (1.0 + theta)
                hit_dates = high_px.loc[s.index, tk].dropna().index
                hit_dates = hit_dates[high_px.loc[hit_dates, tk] >= stop]
                if len(hit_dates):
                    day = hit_dates[0]
                    op = opens.get(day, np.nan)
                    fill = stop_market_fill(stop, op, is_sell=False)
                    out[tk] = float(fill / px0[tk] - 1.0)
                    n_trig += 1
                else:
                    out[tk] = float(cum.iloc[-1])
        else:
            if is_winner:
                hit = cum[cum < -theta]
            else:
                hit = cum[cum > theta]
            if len(hit):
                out[tk] = -theta if is_winner else theta
                n_trig += 1
            else:
                out[tk] = float(cum.iloc[-1])
    return pd.Series(out), n_trig, len(out)


def compute_mode_returns(mode):
    """Monthly returns for one mode + diagnostics.

    Formation at month-end f on the 12-2 signal; holding month f+1.
    Returns dict with gross/net return Series, turnover, leg means,
    stop trigger rates, and per-month trigger counts."""
    cfg = MODE_REGISTRY[mode]
    theta = cfg["theta"]
    fill_model = cfg.get("fill_model", "threshold")
    open_px, high_px, low_px, close, me = _load()
    months = list(me.index)
    n = len(months)
    gross, net, idx = [], [], []
    turn, trig_w, trig_l, n_w, n_l = [], [], [], [], []
    leg_w, leg_l = [], []
    prev_w = pd.Series(dtype=float)
    for f in range(1, n - 1):
        t = months[f]
        pit = set(members_on("sp500", t.date()))
        px = me.iloc[f]
        sig = _formation_signal(me, f).dropna()
        sig = sig[[c for c in sig.index if c in pit and not pd.isna(px[c]) and px[c] >= 5]]
        if len(sig) < 20:
            continue
        ranked = sig.sort_values(ascending=False)
        n_q = max(1, len(ranked) // 5)
        winners = ranked.head(n_q).index.tolist()
        losers = ranked.tail(n_q).index.tolist()
        rw, tw, nw = _leg_realised(open_px, high_px, low_px, close, me, f, winners, theta, True, fill_model)
        rl, tl, nl = _leg_realised(open_px, high_px, low_px, close, me, losers, theta, False, fill_model)
        if len(rw) == 0 or (not cfg["long_only"] and len(rl) == 0):
            continue
        w_ret = float(rw.mean())
        l_ret = float(rl.mean()) if len(rl) else np.nan
        leg_w.append(w_ret)
        leg_l.append(l_ret)
        if cfg["long_only"]:
            ret = w_ret
            w = pd.Series(1.0 / len(rw), index=rw.index)
        else:
            ret = w_ret - l_ret
            w = pd.Series(0.0, index=rw.index.union(rl.index))
            w[rw.index] = 1.0 / len(rw)
            w[rl.index] = -1.0 / len(rl)
        # turnover: sum |w_t - w_{t-1}| over the union of tickers
        if len(prev_w):
            u = w.index.union(prev_w.index)
            to = float((w.reindex(u).fillna(0.0) - prev_w.reindex(u).fillna(0.0)).abs().sum())
        else:
            to = float(w.abs().sum())
        prev_w = w
        gross.append(ret)
        net.append(ret - COST_ONE_WAY * to)
        turn.append(to)
        trig_w.append(tw)
        trig_l.append(tl)
        n_w.append(nw)
        n_l.append(nl)
        idx.append(months[f + 1])
    diags = {
        "turnover": pd.Series(turn, index=pd.DatetimeIndex(idx)),
        "trig_w": pd.Series(trig_w, index=pd.DatetimeIndex(idx)),
        "trig_l": pd.Series(trig_l, index=pd.DatetimeIndex(idx)),
        "n_w": pd.Series(n_w, index=pd.DatetimeIndex(idx)),
        "n_l": pd.Series(n_l, index=pd.DatetimeIndex(idx)),
        "leg_w": pd.Series(leg_w, index=pd.DatetimeIndex(idx)),
        "leg_l": pd.Series(leg_l, index=pd.DatetimeIndex(idx)),
    }
    return {
        "gross": pd.Series(gross, index=pd.DatetimeIndex(idx)),
        "net": pd.Series(net, index=pd.DatetimeIndex(idx)),
        "diags": diags,
    }


def _stats(rets):
    r = pd.Series(rets).dropna()
    if len(r) == 0:
        return {
            "n": 0,
            "mean_mo": np.nan,
            "tstat": np.nan,
            "cagr": np.nan,
            "sharpe": np.nan,
            "maxdd": np.nan,
            "worst": np.nan,
            "skew": np.nan,
            "avg10worst": np.nan,
        }
    eq = (1 + r).cumprod()
    cagr = eq.iloc[-1] ** (12 / len(r)) - 1
    vol = r.std(ddof=1) * np.sqrt(12)
    sharpe = (r.mean() * 12) / vol if vol > 0 else np.nan
    maxdd = (eq / eq.cummax() - 1).min()
    tstat = r.mean() / (r.std(ddof=1) / np.sqrt(len(r))) if r.std() > 0 else np.nan
    return {
        "n": int(len(r)),
        "mean_mo": r.mean(),
        "tstat": tstat,
        "cagr": cagr,
        "sharpe": sharpe,
        "maxdd": maxdd,
        "worst": r.min(),
        "skew": float(r.skew()),
        "avg10worst": float(r.nsmallest(10).mean()),
    }


class SlmomAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    SELF_LOADING = True

    def __init__(self, mode="slmom_15_ew", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown slmom mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return SlmomAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        res = compute_mode_returns(self.mode)
        out = type("SlmomResult", (), {})()
        out.mode = self.mode
        out.returns = res["gross"]
        out.returns_net = res["net"]
        out.equity = (1 + res["gross"]).cumprod()
        out.equity_net = (1 + res["net"]).cumprod()
        out.diags = res["diags"]
        return out


def run_mode(mode):
    return SlmomAlgo.from_registry(mode).run()


def main():
    print("=" * 78)
    print("STOP-LOSS MOMENTUM — Sadaqat, Butt & Demirer (2026), SSRN 7511970")
    print("Paper (Taiwan, Jan 1992-Jul 2022, EW, Table 1): conventional WML")
    print("  +0.3%/mo (t=0.94), skew -0.818, Sharpe 0.049; SL WML +2.8%/mo")
    print("  (t=11.29), skew +0.976, Sharpe 0.591; SL legs W +1.7%, L -1.1%;")
    print("  triggers 9.72% winners / 10.61% losers; avg-10-worst -6.8% vs -19.3%.")
    print("  Robustness (Table A1): 20% -> +2.0%/mo (t=7.81); 30% -> +1.2%/mo.")
    print("US-PIT ADAPTATION (S&P 500, NOT a replication of Asian numbers).")
    print("=" * 78)
    results = {}
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        st = _stats(res.returns)
        stn = _stats(res.returns_net)
        d = res.diags
        trig_w_rate = d["trig_w"].sum() / d["n_w"].sum() if d["n_w"].sum() > 0 else np.nan
        trig_l_rate = d["trig_l"].sum() / d["n_l"].sum() if d["n_l"].sum() > 0 else np.nan
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        results[mode] = (st, stn, trig_w_rate, trig_l_rate)
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(f"  N={st['n']:4d}  window {res.returns.index[0].date()} to {res.returns.index[-1].date()}")
        print(
            f"  GROSS mean {st['mean_mo'] * 100:+6.2f}%/mo (t={st['tstat']:+.2f})"
            f"  CAGR {st['cagr'] * 100:6.2f}%  Sharpe {st['sharpe']:5.3f}  "
            f"skew {st['skew']:+.3f}"
        )
        print(
            f"  NET   mean {stn['mean_mo'] * 100:+6.2f}%/mo (t={stn['tstat']:+.2f})"
            f"  CAGR {stn['cagr'] * 100:6.2f}%  Sharpe {stn['sharpe']:5.3f}"
        )
        print(
            f"  MaxDD {st['maxdd'] * 100:6.2f}%  worst month "
            f"{st['worst'] * 100:+6.2f}%  avg-10-worst "
            f"{st['avg10worst'] * 100:+6.2f}%"
        )
        print(
            f"  Legs: W {d['leg_w'].mean() * 100:+6.2f}%/mo  "
            f"L {d['leg_l'].mean() * 100:+6.2f}%/mo  "
            f"mean turnover {d['turnover'].mean():.2f}/mo"
        )
        print(
            f"  Stop triggers: winners {trig_w_rate * 100:5.2f}%  "
            f"losers {trig_l_rate * 100:5.2f}%  (paper: 9.72% / 10.61%)"
        )
    # head-to-head: SL vs plain control on the same panel
    pc = results["slmom_plain_ew"][0]
    s15 = results["slmom_15_ew"][0]
    print("\n" + "=" * 78)
    print("HEAD-TO-HEAD (gross, same US panel): 15% SL vs plain control")
    print(
        f"  Mean: {s15['mean_mo'] * 100:+.2f}% vs {pc['mean_mo'] * 100:+.2f}%/mo "
        f"(delta {(s15['mean_mo'] - pc['mean_mo']) * 100:+.2f}pp)"
    )
    print(f"  Sharpe: {s15['sharpe']:.3f} vs {pc['sharpe']:.3f}   Skew: {s15['skew']:+.3f} vs {pc['skew']:+.3f}")
    print(
        f"  Worst month: {s15['worst'] * 100:+.2f}% vs {pc['worst'] * 100:+.2f}%"
        f"   MaxDD: {s15['maxdd'] * 100:.2f}% vs {pc['maxdd'] * 100:.2f}%"
    )
    print(f"  Avg-10-worst: {s15['avg10worst'] * 100:+.2f}% vs {pc['avg10worst'] * 100:+.2f}%")
    print("Done.")


if __name__ == "__main__":
    main()
