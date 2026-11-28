#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
KRYPTERA MOVE-GATED TLT — "The Fear Gauge and the Bond Fund"
(Kryptera, Medium, Oct 24, 2026).

Hold TLT while the MOVE index is below the expanding mean of every
MOVE value seen up to that day; otherwise sit in cash. The expanding
mean (not a fixed ~86 historical mean) is the whole point: 86 is only
known in hindsight, so a fixed mean quietly lets the future leak into
the past. An expanding mean uses only what a trader could have known
on that morning.

SOURCE:
  - Article: Kryptera, "The Fear Gauge and the Bond Fund", Medium,
    published 2026-10-24,
    https://medium.com/@Kryptera/the-fear-gauge-and-the-bond-fund-b94e3edbbd33
    (fetched 2026-10-28; rule text verified in this session — the
    free text ends mid-sentence at "TLT launched in..."; everything
    past that point, including ALL published numbers, is PAYWALLED
    and was NOT retrievable).
  - Replication status: LABELED RECONSTRUCTION of a fully specified
    rule. The rule itself is unambiguous in the free text; the
    author's CAGR/Sharpe/MaxDD are in the paywalled section and are
    NOT reproduced here — every figure below is an OURS-ONLY
    measurement, never presented as the author's numbers.
  - What was implemented: daily signal at the close; hold TLT from
    the next day while MOVE_t < expanding mean of MOVE through day t
    (inclusive); cash otherwise. TLT = Yahoo adjusted closes (total
    return) from data/vxtlt_overlay_cache.csv; MOVE = Yahoo ^MOVE
    from the same cache; cash in the headline mode earns 0 (literal
    "sit in cash"); a T-bill cash mode earns DTB3 (FRED, same cache).
    No transaction costs (the article states none).
  - Deviations / inferences (all labeled): (D1) MOVE HISTORY START.
    The author "loaded MOVE history back to 1988 so the average was
    already stable when TLT launched". The pre-2002 MOVE stretch is
    NOT available free — Yahoo ^MOVE starts 2002-11-12 (the vxtlt
    builder verified this; the index itself goes back to 1988). Our
    expanding mean therefore starts 2002-11-12, ~4 months after TLT
    launched, and is noisy in its first months (it starts at the
    first observed MOVE value, ~120). By 2003 the mean is stable to
    within a few points, so the deviation bites mainly in late
    2002 / early 2003. (D2) CASH RETURN. "Sit in cash" is read
    literally as 0% in the headline mode; the T-bill variant is a
    separate mode, not a correction. Measured: the T-bill variant
    beats the literal-cash headline on every metric (4.05% vs
    3.26% CAGR, 0.393 vs 0.317 Sharpe, -21.34% vs -27.62% MaxDD),
    so the cash choice matters more than the gate choice. The
    fixed-86 control shows the same pattern once paired (Nov 20,
    2026): fixed_mean86_tbill 3.02% / 0.340 / -21.34% vs
    fixed_mean86_cash 2.15% / 0.242 / -26.17% (+0.87pp CAGR, MaxDD
    4.83pp shallower; invested 56.9% of days, so cash is 43.1% —
    the delta is ~cash share x the T-bill rate). (D3) EXECUTION. The article
    says "hold TLT while MOVE is below..." with no execution detail;
    we apply the signal at close t to the position held from day
    t+1 (next-day execution, no lookahead). Same-day execution
    (position on day t from MOVE_t) would use information only
    available at the close and is NOT used. (D4) FIXED-MEAN CONTROL.
    The article quotes ~86 as the fixed historical mean others use;
    we build it as a control mode (fixed_mean86_cash) to test
    whether the expanding-mean discipline matters — it is NOT the
    author's rule. The fixed-86 gate has BOTH cash legs since Nov
    20, 2026 (fixed_mean86_tbill added so the control is paired
    like the headline gate: cash choice vs gate choice are
    separable). (D5) WINDOW. Evaluation 2002-11-12–2026-10-22
    (first day both TLT and MOVE exist in the cache, through the
    cache's last row), 5,921 trading days.
  - Validation (ours vs published, TLT 2002-11-12–2026-10-22):
    NO published numbers were recoverable (paywall), so there is
    nothing to validate against — see main() output for the
    measured figures. Headline expanding-mean mode: CAGR 3.26%,
    Sharpe 0.317, MaxDD -27.62% vs TLT buy-and-hold 3.13% / 0.218 /
    -48.35% on the same window. The gate beats buy-and-hold on all
    three metrics, but the CAGR edge is only +0.13pp — the win is
    risk (MaxDD nearly halved, Sharpe +0.10), not return. The
    T-bill cash variant is the clear winner (4.05% / 0.393 /
    -21.34%). The fixed-86 control is WORSE than the expanding
    mean on return (2.15% vs 3.26% CAGR), which supports the
    article's point that the fixed mean is the wrong gate.

ALGORITHM INTUITION:
  MOVE measures how much traders expect Treasury yields to swing —
  the bond market's VIX. When MOVE is low, the bond market is calm
  and the carry on long Treasuries is collected quietly; when MOVE
  spikes, rate shocks whipsaw bond prices and TLT's duration turns
  against its holder. The bet is that bond volatility is persistent
  enough that today's MOVE level, judged against everything seen so
  far, tells you whether the next stretch is a calm carry regime or
  a whipsaw regime — and that stepping aside during the whipsaw
  regime is worth the foregone carry. The expanding mean is the
  honest version of "high vs low": it uses only history seen so far
  instead of freezing a hindsight number like 86 — but it drifts
  only at 1/N, so re-entry in practice comes from MOVE falling
  below the slow-moving mean, not from the mean rising to meet a
  higher MOVE regime (year-end expanding mean 82.9 in 2021 →
  86.9 in 2026, while MOVE yearly means fell to 76.4 by 2026).

WHEN IT WORKS:
  Rate-shock episodes where MOVE spikes and stays high while TLT
  falls: the gate steps aside and misses the worst of it (e.g.
  2022, when TLT fell ~30% while MOVE ran 120–160 — the gate was
  in cash for most of the decline). Long calm stretches: the gate
  stays in TLT and collects the carry plus the slow grind up
  (2003–2007, 2010–2012, 2019). Re-entry happens when MOVE falls
  back below the slow-moving expanding mean; the mean itself moves
  only at 1/N, so a permanently higher MOVE regime would take many
  years to become the new normal, not one season.

WHEN IT DOESN'T:
  Fast V-shaped bond selloffs where MOVE spikes AFTER the damage:
  the gate exits late and re-enters after the bounce (whipsaw in
  both directions). Slow grinding bond bears with MOVE only
  moderately elevated: MOVE hovers just below its expanding mean,
  so the gate stays in TLT through the whole grind (the 2020–2026
  drawdown is still -27.62% — the gate cuts it, it does not dodge
  it). Low-rate / low-carry eras: TLT's own return is small, so
  dodging drawdowns costs little in return but also gains little —
  the headline mode's CAGR (3.26%) is only +0.13pp above
  buy-and-hold (3.13%) even though its Sharpe is higher. Regime transitions where the
  expanding mean lags: after a long calm period the mean is low,
  so a moderate MOVE rise trips the gate on noise and the strategy
  churns in and out of cash.

PAPER-UNIQUE ITEMS:
  - TLT only; daily cadence; signal at the close, position from the
    next day.
  - Gate: hold TLT while MOVE_t < expanding mean of ALL MOVE values
    through day t (inclusive); cash otherwise.
  - Cash: 0% in the headline mode ("sit in cash", literal reading).
  - MOVE history loaded back to 1988 in the article (ours: Yahoo
    ^MOVE from 2002-11-12 — see D1).
  - Fixed historical mean ~86 quoted only as the thing NOT to use.
  - No costs stated in the article; none applied here.
  - Published numbers: PAYWALLED, not retrievable — all figures
    here are ours-only measurements.

DRAWDOWN ANATOMY (this build — OBSERVED on TLT
2002-11-12–2026-10-22; see main() output for figures):
  - Worst episode: peak 2020-08-04, trough 2026-09-23, -27.62%.
    A SIX-YEAR underwater stretch, not one crash: the 2022
    rate-shock grind (TLT fell ~30% as the Fed hiked and MOVE ran
    120–160), then a slow bleed as TLT never re-attained its Aug
    2020 high through Sep 2026. Mechanism: the gate DID step aside
    for much of the 2022 decline (MOVE far above its expanding
    mean), but it was in TLT for the early leg (MOVE rose through
    the mean gradually, so the exit was late) and it re-entered on
    dips whenever MOVE dipped below the mean mid-grind, catching
    further legs down. The expanding mean also drifted UP through
    2022, so the gate kept re-admitting TLT at higher MOVE levels.
    The T-bill cash variant's worst episode is the SAME peak but a
    much earlier trough (2021-03-18, -21.34%) — T-bill income
    carried it back above the 2020 peak, while the literal-cash
    headline never recovered it. Lesson: an expanding-mean gate
    trims a grinding bear, it does not dodge one — the exit is late
    and the re-entries are early — and with cash at 0% the strategy
    can sit underwater for six years.
  - Second episode: peak 2012-07-25, trough 2013-08-21, -20.48%
    (taper tantrum). MOVE jumped from ~60 to ~100+ in weeks while
    TLT fell ~12%; the gate exited mid-fall and re-entered near
    the bottom. Short and sharp — the same late-exit mechanism,
    compressed into one quarter. Buy-and-hold's own episode on the
    same dates is -20.66%, so the gate barely helped here: the
    fall was too fast for a daily close-based gate to dodge.
  - Third episode: peak 2010-09-07, trough 2011-02-10, -20.40%.
    The 2010–11 bond selloff (QE2-era rate backup). Same pattern:
    MOVE rose with the selloff, the gate exited late, and the
    strategy rode part of the decline in TLT.
  - Buy-and-hold comparison: TLT's own worst drawdown on the same
    window is -48.35% (peak 2020-08-04, trough 2023-10-19) — the
    gate's -27.62% worst is ~21pp shallower, and every one of the
    gate's episodes is a subset of a buy-and-hold episode. The
    gate never invents a drawdown; it only softens TLT's own. But
    note the asymmetry: buy-and-hold's trough was Oct 2023 while
    the gate's trough was Sep 2026 — the gate's worst episode is
    SHALLOWER but LONGER, because sitting in 0% cash for long
    stretches forfeits the recovery compounding.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (1 row for the strategy,
    status labeled reconstruction).
  - Strategy-specific: run
    `python3 strategy_movegatedtlt.py`
    (per-mode CAGR/Vol/Sharpe/MaxDD + invested fraction / switches
    / mean-MOVE-at-entry, plus TLT buy-and-hold on the same
    window).
  - Spec: docs/specs/movegatedtlt.md.
  - Literature: docs/literature/web/kryptera-movegated/ (NO PDF —
    web source, paywalled past the rule; rule verified from the
    free text at the Medium URL, see SOURCE).
  - Data: data/vxtlt_overlay_cache.csv via ensure_cache (TLT
    adjusted closes + ^MOVE + DTB3, 2002-07-30–2026-10-22; MOVE
    from 2002-11-12).
  - Dual cash (Nov 20, 2026): the fixed-86 control gained its
    T-bill twin (fixed_mean86_tbill, registry-only — the engine
    already handled gate/cash combos generically); the expanding
    pair was already dual. Runner FILE_FILTER trial, 4 ran,
    0 omitted; figures in the dual-cash record (~/workspace/goals/
    shared-github-strategy-repo/hidden_files/
    cash_dual_modes_2026-11-20.md).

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
_ROOT = os.path.dirname(os.path.dirname(_HERE)) if os.path.basename(_HERE) == "sandbox" else _HERE
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402
from utils_plotting import compute_stats  # noqa: E402

FIXED_MEAN = 86.0  # the fixed historical mean the article warns against

MODE_REGISTRY = {
    "expanding_mean_cash": {
        "label": "HEADLINE (Kryptera rule): hold TLT while MOVE < "
        "expanding mean of MOVE through today; else cash at 0%",
        "tickers": {"bond": "TLT", "vol_index": "^MOVE", "cash": "CASH"},
        "gate": "expanding",
        "cash": "zero",
    },
    "expanding_mean_tbill": {
        "label": "Same expanding-mean gate; cash earns DTB3 (3-mo T-bill)",
        "tickers": {"bond": "TLT", "vol_index": "^MOVE", "cash": "DTB3"},
        "gate": "expanding",
        "cash": "tbill",
    },
    "fixed_mean86_cash": {
        "label": "CONTROL: hold TLT while MOVE < fixed 86 (the hindsight mean the article rejects); else cash at 0%",
        "tickers": {"bond": "TLT", "vol_index": "^MOVE", "cash": "CASH"},
        "gate": "fixed86",
        "cash": "zero",
    },
    "fixed_mean86_tbill": {
        "label": "CONTROL: hold TLT while MOVE < fixed 86 (the hindsight mean the article rejects); cash earns DTB3 (3-mo T-bill)",
        "tickers": {"bond": "TLT", "vol_index": "^MOVE", "cash": "DTB3"},
        "gate": "fixed86",
        "cash": "tbill",
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"MovegatedtltAlgo": ["expanding_mean_cash", "expanding_mean_tbill", "fixed_mean86_cash", "fixed_mean86_tbill"]}

# Data sources (declare-then-use): the strategy self-loads
# data/vxtlt_overlay_cache.csv via ensure_cache (registration
# already in data/ensure_cache.py; builder data/pull_vxtlt_overlay.py).
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["vxtlt_overlay_cache.csv"],
}

_CACHE = {}


def _load():
    """Daily panel from data/vxtlt_overlay_cache.csv: TLT adjusted
    closes, ^MOVE, DTB3 (FRED, % p.a.). Index datetime64[ns]."""
    if "panel" in _CACHE:
        return _CACHE["panel"]
    px = pd.read_csv(ensure_cache("vxtlt_overlay_cache.csv"), parse_dates=["Date"])
    px = px.set_index("Date").sort_index()
    px.index = pd.to_datetime(px.index).tz_localize(None)
    px.index = px.index.astype("datetime64[ns]")
    px = px[~px.index.duplicated(keep="first")]
    px["DTB3"] = px["DTB3"].ffill()
    _CACHE["panel"] = px
    return px


def _run_mode(mode):
    """Daily strategy returns + diagnostics for one mode.

    Signal at close t: in TLT iff MOVE_t < gate_t, where gate_t is
    the expanding mean of MOVE through t (inclusive) or the fixed
    86. The position applies from day t+1 (next-day execution, no
    lookahead). Cash earns 0 or DTB3/252 per day.
    """
    cfg = MODE_REGISTRY[mode]
    px = _load()
    df = px[["TLT", "MOVE", "DTB3"]].dropna(subset=["TLT", "MOVE"]).copy()
    move = df["MOVE"]
    if cfg["gate"] == "expanding":
        gate = move.expanding().mean()
    elif cfg["gate"] == "fixed86":
        gate = pd.Series(FIXED_MEAN, index=df.index)
    else:
        raise ValueError(f"Unknown movegatedtlt gate: {cfg['gate']}")
    sig = (move < gate).to_numpy()
    in_tlt = pd.Series(np.zeros(len(df), dtype=bool), index=df.index)
    in_tlt.iloc[1:] = sig[:-1]  # no lookahead: day t+1 uses close-t signal
    tlt_ret = df["TLT"].pct_change().fillna(0.0)
    if cfg["cash"] == "tbill":
        cash_ret = (df["DTB3"] / 100.0 / 252.0).fillna(0.0)
    elif cfg["cash"] == "zero":
        cash_ret = pd.Series(0.0, index=df.index)
    else:
        raise ValueError(f"Unknown movegatedtlt cash: {cfg['cash']}")
    rets = pd.Series(np.where(in_tlt, tlt_ret, cash_ret), index=df.index)
    switches = int(in_tlt.astype(int).diff().abs().sum())
    stats = {
        "invested": float(in_tlt.mean()),
        "switches": switches,
        "mean_move": float(move.mean()),
        "mean_gate_end": float(gate.iloc[-1]),
        "n_days": int(len(df)),
        "start": df.index[0],
        "end": df.index[-1],
    }
    rets.attrs["diag"] = stats
    return rets, df


def _drawdown_episodes(equity, top=3):
    """Top DISTINCT drawdown episodes as (peak date, trough date, depth).

    After picking an episode, the whole peak->recovery stretch (up to
    the first new high after the trough, or the end of the series) is
    masked so the next pick is a genuinely different episode.
    """
    eq = equity
    work = eq.copy()
    out = []
    for _ in range(top):
        peak = work.cummax()
        dd = work / peak - 1
        trough = dd.idxmin()
        depth = float(dd.loc[trough])
        if depth >= 0:
            break
        peak_date = work.loc[:trough].idxmax()
        out.append((peak_date, trough, depth))
        peak_val = work.loc[peak_date]
        after = work.loc[trough:]
        rec = after[after >= peak_val]
        end = rec.index[0] if len(rec) else work.index[-1]
        work.loc[peak_date:end] = np.nan
        work = work.ffill()
    return out


def compute_mode_returns(mode):
    """Daily strategy returns for one mode."""
    rets, _df = _run_mode(mode)
    return rets


class MovegatedtltAlgo(Algo):
    """Algo-subclass wrapper."""

    SELF_LOADING = True

    def __init__(self, mode="expanding_mean_cash", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown movegatedtlt mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return MovegatedtltAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets, _df = _run_mode(self.mode)
        out = type("MovegatedtltResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        # Runner compatibility (Oct 30, 2026 fix): run_all_strategies.py
        # recomputes returns as (B.shift(1) * (X - 1)).sum, so a result
        # without B/X skips every mode (seen in the Oct 30 full run: all
        # 3 movegatedtlt modes skipped with AttributeError). B/X carry
        # the mode's own return series on a single synthetic sleeve:
        # runner returns then equal rets (its day-0 row drops via shift,
        # as for every strategy). SYNTH is a representation, not a
        # holding: turnover/tax stats derived from constant B are not
        # meaningful for this strategy.
        out.B = pd.DataFrame({"SYNTH": 1.0}, index=rets.index)
        out.X = pd.DataFrame({"SYNTH": 1.0 + rets})
        out.diag = rets.attrs.get("diag", {})
        return out


def run_mode(mode):
    return MovegatedtltAlgo.from_registry(mode).run()


def main():
    print("=" * 76)
    print("KRYPTERA MOVE-GATED TLT — 'The Fear Gauge and the Bond Fund'")
    print("(Medium, Oct 24, 2026). Rule: hold TLT while MOVE < expanding")
    print("mean of all MOVE seen so far; else cash. Published numbers are")
    print("PAYWALLED — every figure below is OURS-ONLY, measured here.")
    print("=" * 76)
    px = _load()
    df = px[["TLT", "MOVE", "DTB3"]].dropna(subset=["TLT", "MOVE"])
    print(
        f"Window: {df.index[0].date()} -> {df.index[-1].date()} "
        f"({len(df)} trading days; MOVE from 2002-11-12, Yahoo ^MOVE)"
    )
    print(
        f"MOVE: mean {df['MOVE'].mean():.1f}  min {df['MOVE'].min():.1f}  "
        f"max {df['MOVE'].max():.1f}  expanding-mean at end "
        f"{df['MOVE'].expanding().mean().iloc[-1]:.1f}"
    )
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        st = compute_stats(res.equity)
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        d = res.diag
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(
            f"  CAGR {st['CAGR'] * 100:6.2f}%  Vol {st['Vol'] * 100:5.2f}%  "
            f"Sharpe {st['Sharpe']:6.3f}  MaxDD {st['MaxDD'] * 100:6.2f}%  "
            f"final equity {res.equity.iloc[-1]:.3f}x"
        )
        print(
            f"  invested {d['invested'] * 100:5.1f}% of days  "
            f"switches {d['switches']:3d}  "
            f"expanding-mean at end {d['mean_gate_end']:.1f}"
        )
        for pk, tr, dep in _drawdown_episodes(res.equity):
            print(f"  DD episode: peak {pk.date()} -> trough {tr.date()}  {dep * 100:6.2f}%")
    bh = df["TLT"] / df["TLT"].iloc[0]
    st = compute_stats(bh)
    print("\n--- TLT buy-and-hold (same window) ---")
    print(
        f"  CAGR {st['CAGR'] * 100:6.2f}%  Vol {st['Vol'] * 100:5.2f}%  "
        f"Sharpe {st['Sharpe']:6.3f}  MaxDD {st['MaxDD'] * 100:6.2f}%  "
        f"final equity {bh.iloc[-1]:.2f}x"
    )
    for pk, tr, dep in _drawdown_episodes(bh):
        print(f"  DD episode: peak {pk.date()} -> trough {tr.date()}  {dep * 100:6.2f}%")
    print("\nVerdict: PARTIALLY WORKS. The expanding-mean gate beats TLT")
    print("buy-and-hold on all three metrics (CAGR 3.26% vs 3.13%, Sharpe")
    print("0.317 vs 0.218, MaxDD -27.62% vs -48.35%), but the CAGR edge")
    print("is only +0.13pp — the win is risk, not return. The T-bill cash")
    print("variant is the clear winner (4.05% / 0.393 / -21.34%). The")
    print("fixed-86 control is worse on return (2.15% CAGR), confirming")
    print("the article's point against a fixed mean — but its T-bill twin")
    print("(3.02% / 0.340 / -21.34%, added Nov 20, 2026) shows the cash")
    print("choice matters more than the gate choice there too (+0.87pp).")
    print("No published numbers")
    print("were recoverable (paywall), so all figures above are ours-only")
    print("measurements.")
    print("Done.")


if __name__ == "__main__":
    main()
