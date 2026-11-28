#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
STOP-LOSS MOMENTUM — Sadaqat, Butt & Demirer (2026), SSRN 7511970.

Conventional cross-sectional momentum is weak or absent across much of
emerging Asia (Taiwan, China, Indonesia, Malaysia, South Korea: -0.2%
to +0.3%/mo). The paper shows the outcome depends on WHEN positions are
exited, not on whether continuation exists: replace discretionary exits
with a predefined 15% stop-loss on BOTH legs and the same momentum
portfolio earns +2.8% to +5.3%/mo with three-factor alphas of +3.0% to
+5.3%/mo, beating volatility-scaled, rank-based and sign-based variants
in every market, and cutting the average momentum crash from as much as
44% to below 10%.

Rule (paper §2.2): each month, sort stocks into quintiles on cumulative
returns over months t-12 to t-2; hold the winner-minus-loser portfolio
with monthly rebalancing; impose a 15% stop on both legs — a winner is
sold once it has fallen 15% within the month (cumulative daily return
from the formation close), a short is covered once the stock has risen
15% above its short-sale price. Stops are triggered for 9.72% of winner
and 10.61% of loser positions, so the rule adds little turnover to the
monthly rebalancing the conventional strategy already requires.

SOURCE:
  - Paper: Mohsin Sadaqat, Hilal Anwar Butt & Riza Demirer (2026),
    "Risk Mitigation of Momentum Strategy Using Stop-Loss Rules",
    SSRN 7511970, 32 pp., posted 23 Sep 2026 (not peer-reviewed).
    DOI 10.2139/ssrn.7511970.
    https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7511970
  - Replication status: LABELED RECONSTRUCTION — the rule is exact
    per the full text (PDF on disk, see WHERE TO FIND RESULTS), but
    the universe/window differ: the paper trades single stocks in five
    Asian markets on LSEG data, Jan 1992–Jul 2022; this build trades
    S&P 500 point-in-time members, 2016–2026. The Asian headline
    numbers are therefore NOT replicated here; this build tests
    whether the stop-loss overlay also transforms momentum in a US
    large-cap universe where conventional momentum DOES exist.
  - What was implemented: quintile sort on cumulative price returns
    over months t-12 to t-2 (no skip beyond the t-1 exclusion, exactly
    as the paper's formation window); equal-weighted winner/loser
    legs; monthly rebalancing; within the holding month, daily
    cumulative return from the formation month-end close is checked
    for every portfolio stock — a winner is exited the first day its
    cumulative return is <= -theta, a loser is covered the first day
    its cumulative return is >= +theta; the exited position earns 0
    for the rest of the month (cash). Realized leg return = return to
    the exit day if stopped, else the full-month return. WML =
    mean(winner realized) - mean(loser realized), as in the paper.
  - Deviations: (D1) Universe S&P 500 PIT members (paper: Taiwan,
    China, Indonesia, Malaysia, South Korea single stocks, 674–4,583
    firms per market). (D2) Window 2016–2026 (panel starts Jan 2015;
    first 12-2 formation holding month is Mar 2016). (D3) Price
    returns, not total returns (the panel has no dividends). (D4)
    Stop trigger checked on daily CLOSES (the paper says "at any
    point in a month"; intraday breach is unobservable in our panel,
    so a gap through the threshold on the trigger day can make the
    realized loss slightly exceed theta — labeled). (D5) Exited
    proceeds earn 0 (the paper is silent on proceeds; Han et al.
    2016, whose rule this follows, put proceeds in T-bills — our 0
    is the conservative choice, labeled). (D6) Price >= $5 filter and
    >= 50 eligible stocks per formation month (paper: no price
    filter stated). (D7) No transaction costs. (D8) VW mode weights
    use market cap = month-end close x latest PIT quarterly shares
    outstanding (fundamentals_pit_q.csv); the paper is EW only.
  - SIBLING BUILD (2026-10-27 deep hunt): sandbox_strategy_slmom.py
    implements the SAME paper with the SAME trigger logic but a
    different exit price — a stopped position realises exactly
    +/-theta (the paper's "prevents losses greater than the
    threshold" construction, §2.2.4). Trigger rates agree to 0.1pp
    (6.46%/13.32% there vs 6.49%/13.42% here; the 0.03pp gap is the
    one-month window shift), but the verdict flips: +0.46%/mo there
    vs -0.10%/mo here. The entire difference is the fill:
    at-threshold execution is the paper's stated construction but is
    NOT executable from daily closes without intraday data;
    trigger-day-close execution is what a daily-close implementation
    can actually do. Read the pair together — the stop-loss edge on
    US large caps is execution-assumption-dependent.
  - Validation (paper, LSEG, Jan 1992–Jul 2022, EW quintile WML):
    Taiwan SL +2.8%/mo (t=11.29), Sharpe 0.591, skew +0.976,
    3-factor alpha +3.0%/mo (t=11.19), vs conventional +0.3%/mo
    (t=0.94), Sharpe 0.049. Other markets SL WML: China +3.2%/mo
    (t=6.78, SR 0.360), Indonesia +5.2%/mo (t=16.78, SR 0.876),
    Malaysia +3.6%/mo (t=13.50, SR 0.704), South Korea +5.3%/mo
    (t=14.43, SR 0.753). Average of the 10 largest monthly crashes:
    -6.8% under SL vs -19.3% conventional (Taiwan). Robustness
    (Taiwan, Table A1): 20% threshold WML +2.0%/mo (t=7.81,
    SR 0.409); 30% threshold +1.2%/mo (t=4.33, SR 0.226).
  - DISTINCTION FROM Han et al. (2016) "Taming Momentum Crashes":
    same 15% stop idea on US CRSP (deciles, 1926–2013, worst monthly
    loss -49.79% -> -17.43% EW). This paper's contribution is the
    Asian-markets test where conventional momentum is ABSENT, plus
    the head-to-head win over vol-scaled / rank / sign variants.
    No Han-2016 build exists in the library; this file's conv_ew
    control + sl15_ew pair is the closest US-analog test of both.

ALGORITHM INTUITION:
  Momentum crashes are not a failure of the ranking — they are a
  failure of the exit. A winner that collapses mid-month and a loser
  that squeezes mid-month both do their damage INSIDE the holding
  month, while the conventional strategy watches from the sidelines
  until month-end. A predefined 15% stop converts the worst
  intra-month moves into capped, known losses (about 10% of positions
  trigger in the paper) while leaving the upside uncapped — the
  position is only cut when it has already moved 15% against you.
  The bet is that continuation lives in the stocks that DON'T trip
  the stop, and that the disposition effect (investors closing
  winners early, holding losers too long) makes the exit rule, not
  the entry rule, the binding constraint on momentum payoffs.

WHEN IT WORKS:
  The paper's headline case is markets where conventional momentum is
  weak/absent (emerging Asia, retail-dominated, Taiwan ~75% retail
  flow): there the stop-loss overlay is the difference between a
  dead strategy (+0.3%/mo) and a very live one (+2.8%/mo). It also
  stays profitable in the highest market-volatility quintile, where
  the vol-scaled / rank / sign alternatives earn negative or
  near-zero returns. Crash protection is the mechanism: the average
  of the 10 worst months improves from -19.3% to -6.8% (Taiwan).

WHEN IT DOESN'T:
  The overlay cannot create continuation where none exists in the
  underlying ranking — it amplifies a ranking, it does not invent
  one. In strongly trending months the stop fires on winners that
  would have recovered by month-end (whipsaw cost), and the realized
  loss on a gapping stock exceeds the 15% threshold by the size of
  the gap. As a monthly-rebalanced long-short it still carries full
  quintile turnover plus stop-triggered exits, and the short leg
  remains exposed to squeezes that gap through +15% before the
  close-based trigger can act. The paper's 2.8–5.3%/mo figures are
  Asian-market, 1992–2022, LSEG — do NOT expect them on US
  large caps; this build is a US-analog test, not a replication.

PAPER-UNIQUE ITEMS:
  - Formation: quintiles (not deciles) on cumulative returns over
    months t-12 to t-2 (11-month window, most recent month omitted
    to kill short-term reversal).
  - Stop: theta = 15% on BOTH legs, checked on cumulative DAILY
    returns within the holding month from the formation close.
    Winner sold if cumret <= -15%; loser covered if cumret >= +15%.
  - Trigger rates (Taiwan): 9.72% of winners, 10.61% of losers.
  - Alternatives beaten in every market: volatility-scaled (Barroso
    & Santa-Clara 2015), rank-based and sign-based (Chen et al.
    2021 — the seed of this hunt; our ranksignmom sandbox build
    implements those two variants on the same US panel).
  - Robustness thresholds: 20% -> +2.0%/mo, 30% -> +1.2%/mo
    (Taiwan, Table A1); the inference survives the threshold choice.

DRAWDOWN ANATOMY (this build — observed on S&P 500 PIT 2016–2026,
N=128 months, Mar 2016–Oct 2026; see main() output for figures):
  - The stop overlay does NOT cut drawdown on this universe — it
    deepens it. sl15_ew MaxDD -47.39% vs conv_ew control -37.43%;
    sl10_ew -44.41%, sl20_ew -45.99%, sl30_ew -46.65%, sl15_vw
    -48.94%. The spread's drawdowns here come from gradual drift
    and whipsaw, not the gap crashes the stop is designed to cap.
  - Mar 2020 (COVID crash, verified by hand): 90.3% of winners
    tripped the 15% stop, locking in ~-15% each, while the
    unstopped winner leg ended the month at -13.77% — the stop
    made the crash month WORSE for the spread (+11.81% stopped vs
    +15.87% unstopped). In a market-wide crash the stop fires on
    nearly every winner at once; it protects against single-stock
    blowups, not systematic drawdowns.
  - Loser-leg trigger rate (13.42% at 15%) exceeds the winner rate
    (6.49%), matching the paper's asymmetry in direction (paper
    Taiwan: 9.72% winners / 10.61% losers) — the mechanics fire
    correctly; the sign of the payoff difference is a market
    difference, not a bug.
  Lesson: judge the overlay against the conv_ew control in the SAME
  universe and window. On US large caps the stop is a cost, not
  insurance: every threshold (10/15/20/30%) earns less than the
  no-stop control, monotonically worse as the threshold tightens
  toward the paper's 15%.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved).
  - Strategy-specific: run
    `python3 research/sandbox/sandbox_strategy_stoplossmom.py`
    (per-mode mean monthly spread / CAGR / Sharpe / MaxDD).
  - Spec: docs/specs/stoplossmom.md.
  - Literature: docs/literature/sadaqat_butt_demirer_stoplossmom_2026/
    (sadaqat_butt_demirer_stoplossmom_2026.pdf — full 32 pp. SSRN
    PDF; source.md).
  - Data: data/sp500_ohlcv.parquet via ensure_cache (daily OHLCV
    2015-01-02–2026-10-09) + PIT membership via
    data.investable_universe + PIT shares from
    data/fundamentals_pit_q.csv (VW mode only).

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

MODE_REGISTRY = {
    "sl15_ew": {"label": "SL 15% (paper headline), quintile WML, EW", "theta": 0.15, "weight": "ew"},
    "sl10_ew": {"label": "SL 10% (Han et al. variant), quintile WML, EW", "theta": 0.10, "weight": "ew"},
    "sl20_ew": {"label": "SL 20% (paper Table A1), quintile WML, EW", "theta": 0.20, "weight": "ew"},
    "sl30_ew": {"label": "SL 30% (paper Table A1), quintile WML, EW", "theta": 0.30, "weight": "ew"},
    "conv_ew": {"label": "Conventional momentum, no stop (control), EW", "theta": None, "weight": "ew"},
    "sl15_vw": {"label": "SL 15% (paper headline), quintile WML, VW", "theta": 0.15, "weight": "vw"},
}

_CACHE = {}


def _load():
    if "panels" in _CACHE:
        return _CACHE["panels"]
    raw = pd.read_parquet(ensure_cache("sp500_ohlcv.parquet")).sort_index()
    close = raw["Close"].copy()
    close.columns = [str(c).replace(".", "-") for c in close.columns]
    me = close.resample("ME").last()
    me.index = me.index.normalize()
    _CACHE["panels"] = (close, me)
    return _CACHE["panels"]


def _mcap_at(me, date):
    if "shares" not in _CACHE:
        f = pd.read_csv(
            os.path.join(_ROOT, "data", "fundamentals_pit_q.csv"),
            usecols=["symbol", "acceptedDate", "weightedAverageShsOutDil"],
        )
        f = f.dropna(subset=["weightedAverageShsOutDil"])
        f["acceptedDate"] = pd.to_datetime(f["acceptedDate"])
        f = f.sort_values("acceptedDate")
        _CACHE["shares"] = f
    f = _CACHE["shares"]
    sub = f[f["acceptedDate"] <= pd.Timestamp(date)]
    last = sub.drop_duplicates("symbol", keep="last").set_index("symbol")["weightedAverageShsOutDil"].astype(float)
    px = me.loc[pd.Timestamp(date)]
    common = px.index.intersection(last.index)
    return px[common] * last[common]


def _leg_realized(close_hold, base_px, tickers, theta, is_long):
    """Realized price return for one leg over the holding month.

    close_hold: daily closes within the holding month (rows = days).
    base_px: formation month-end close per ticker.
    If theta is None: full-month return. Else: first day the cumulative
    return from base breaches -theta (long) / +theta (short) exits the
    position at that day's close; realized return is the return to the
    exit day, 0 thereafter (cash). Returns a Series of realized price
    returns indexed by ticker, plus the trigger rate.
    """
    sub = close_hold[tickers]
    cum = sub.div(base_px[tickers], axis=1) - 1.0
    full = cum.iloc[-1]
    if theta is None:
        return full, 0.0
    if is_long:
        breach = cum <= -theta
    else:
        breach = cum >= theta
    # first breach day per ticker (NaN if never)
    first = breach.idxmax()
    never = ~breach.any()
    first = first.where(~never, np.nan)
    realized = full.copy()
    trig = 0
    for t in tickers:
        d = first.get(t, np.nan)
        if pd.notna(d):
            realized[t] = cum.loc[d, t]
            trig += 1
    return realized, trig / max(1, len(tickers))


def compute_mode_returns(mode):
    """Monthly quintile WML spread returns for one mode.

    Formation at month-end f on cumulative returns over months f-12..f-1;
    holding month f+1 with intra-month stops (daily closes).
    """
    cfg = MODE_REGISTRY[mode]
    close, me = _load()
    # formation signal: cumret over months f-12..f-1
    form = me.shift(1) / me.shift(13) - 1
    months = list(me.index)
    n = len(months)
    out, idx, trig_w, trig_l = [], [], [], []
    for f in range(1, n - 1):
        t = months[f]
        pit = set(members_on("sp500", t.date()))
        px = me.iloc[f]
        sig = form.iloc[f].dropna()
        elig = [c for c in sig.index if c in pit and not pd.isna(px[c]) and px[c] >= 5]
        if len(elig) < 50:
            continue
        s = sig[elig].sort_values(ascending=False)
        n_q = max(1, len(s) // 5)
        winners = s.head(n_q).index.tolist()
        losers = s.tail(n_q).index.tolist()
        # daily closes in the holding month (f+1)
        t_next = months[f + 1]
        start = t + pd.Timedelta(days=1)
        hold = close.loc[start:t_next]
        if hold.empty:
            continue
        base = px
        rw, tw = _leg_realized(hold, base, winners, cfg["theta"], True)
        rl, tl = _leg_realized(hold, base, losers, cfg["theta"], False)
        trig_w.append(tw)
        trig_l.append(tl)
        if cfg["weight"] == "ew":
            w_ret = rw.mean()
            l_ret = rl.mean()
        else:
            mcap = _mcap_at(me, t)
            wmc = mcap.reindex(winners).fillna(0.0)
            lmc = mcap.reindex(losers).fillna(0.0)
            if wmc.sum() <= 0 or lmc.sum() <= 0:
                continue
            w_ret = float((rw * wmc / wmc.sum()).sum())
            l_ret = float((rl * lmc / lmc.sum()).sum())
        out.append(float(w_ret - l_ret))
        idx.append(t_next)
    res = pd.Series(out, index=pd.DatetimeIndex(idx))
    res.attrs["trig_w"] = float(np.mean(trig_w)) if trig_w else np.nan
    res.attrs["trig_l"] = float(np.mean(trig_l)) if trig_l else np.nan
    return res


def _stats(rets):
    r = pd.Series(rets).dropna()
    if len(r) == 0:
        return {"n": 0, "mean_mo": np.nan, "tstat": np.nan, "cagr": np.nan, "sharpe": np.nan, "maxdd": np.nan}
    eq = (1 + r).cumprod()
    cagr = eq.iloc[-1] ** (12 / len(r)) - 1
    vol = r.std(ddof=1) * np.sqrt(12)
    sharpe = (r.mean() * 12) / vol if vol > 0 else np.nan
    maxdd = (eq / eq.cummax() - 1).min()
    tstat = r.mean() / (r.std(ddof=1) / np.sqrt(len(r))) if r.std() > 0 else np.nan
    return {"n": int(len(r)), "mean_mo": r.mean(), "tstat": tstat, "cagr": cagr, "sharpe": sharpe, "maxdd": maxdd}


class StoplossmomAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    SELF_LOADING = True

    def __init__(self, mode="sl15_ew", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown stoplossmom mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return StoplossmomAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets = compute_mode_returns(self.mode)
        out = type("StoplossmomResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        return out


def run_mode(mode):
    return StoplossmomAlgo.from_registry(mode).run()


def main():
    print("=" * 76)
    print("STOP-LOSS MOMENTUM — Sadaqat, Butt & Demirer (2026), SSRN 7511970")
    print("Paper (Asian markets, 1992-2022): SL15 WML Taiwan +2.8%/mo (t=11.29),")
    print("  SR 0.591; China +3.2%, Indonesia +5.2%, Malaysia +3.6%, Korea +5.3%;")
    print("  conventional +0.3%/mo. THIS BUILD: S&P 500 PIT US analog, 2016-2026.")
    print("=" * 76)
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        st = _stats(res.returns)
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        tw = res.returns.attrs.get("trig_w", float("nan"))
        tl = res.returns.attrs.get("trig_l", float("nan"))
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(
            f"  N={st['n']:4d}  mean spread {st['mean_mo'] * 100:+6.2f}%/mo "
            f"(t={st['tstat']:+.2f})  CAGR {st['cagr'] * 100:6.2f}%  "
            f"Sharpe {st['sharpe']:5.3f}  MaxDD {st['maxdd'] * 100:6.2f}%"
        )
        if tw == tw:
            print(
                f"  stop trigger rate: winners {tw * 100:5.2f}%  losers {tl * 100:5.2f}% (paper Taiwan: 9.72% / 10.61%)"
            )
    print("\nDone.")


if __name__ == "__main__":
    main()
