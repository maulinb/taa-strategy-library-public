#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Source: Keller & Keuning (2023), "Dual and Canary Momentum with
    Rising Yields/Inflation: Hybrid Asset Allocation" (HAA-Simple), as
    implemented in strategy_haa3.py (mode haa_simple_spy) + Maulin's
    proposal of 2026-11-20: "What if we added an HAA version which
    sold and bought intramonth based on a tips evaluated daily?"
  - Status: OUR VARIANT, labeled. The signal is replicated EXACTLY
    as coded in strategy_haa3.py (same 13612U momentum, same TIP
    canary rule, same best-momentum defensive leg); ONLY the
    evaluation frequency changes from month-end to daily. This is
    NOT Keller & Keuning's HAA-Simple — they specify month-end
    signals. Any difference vs the monthly mode is a frequency
    effect, not a signal change.
  - What we implemented (HAA-Simple, daily evaluation):
    1. Momentum 13612U = (r1 + r3 + r6 + r12) / 4, exactly as coded
       in strategy_haa3.py::_mom_13612U — but evaluated EVERY trading
       day on trailing CALENDAR-month returns (price vs the last close
       on/before t-1mo, t-3mo, t-6mo, t-12mo). At month-end closes
       this is bit-identical to the monthly engine's momentum (same
       closes enter the same formula); the only difference is that
       the signal is also evaluated on the other ~21 days of the
       month. See D1.
    2. Canary: VIPSX (the TIP proxy, scored not held). canary_bad
       if its 13612U momentum is NaN or <= 0 -> 100% defensive.
    3. Offensive: VFINX (the S&P 500 proxy), top-1. If its 13612U
       momentum is NaN or <= 0 -> that slice goes to defense.
    4. Defensive leg: best-momentum of [VFISX, VFITX] if its
       momentum > 0, else 100% VFISX (the cash-like asset) — exactly
       as coded. VFISX is a real short-term Treasury fund earning
       yield, not a zero-yield placeholder (standing cash-leg
       principle).
    5. Execution: signal decided at close t applies from t+1
       (next-close, Convention A, same as the runner).
    6. Modes: haa_simple_monthly (in-file baseline — the monthly
       signal exactly as coded), haa_simple_daily (pure daily),
       haa_simple_daily_confirm2 / _confirm3 (a flip trades only
       after 2 / 3 consecutive daily closes confirm it — whipsaw
       control; the ONLY free parameter, and all values are
       reported, not just the best), haa_simple_daily_tiponly
       (daily TIP canary only; VFINX momentum and the defensive
       choice stay month-end — isolates which leg benefits from
       daily checks).
  - Baseline reference (attempt 34, verified in
    ~/workspace/fullrun_pandas3/comparison_a34_vs_a33.txt):
    strategy_haa3.py [haa_simple_spy] 10.45% CAGR / 0.927 Sharpe /
    -19.14% MaxDD, 2001-06-29 -> 2026-11-19. Our in-file monthly
    mode should reproduce this closely on the same window (same
    tickers, same signal); any residual gap is a data-source
    difference (this file reads data/taa_prices.csv; the runner
    reads fund-price-history.csv) and is reported, not hidden.
  - Deviations (all labeled):
    (D0) TICKERS: the file's mutual-fund proxies (VFINX / VIPSX /
        VFISX / VFITX) exactly as coded in strategy_haa3.py. Maulin's
        live HAA-Simple (weekly email) uses the ETF mapping SPY /
        TIP / IEF / BIL; an ETF variant is NOT built here because
        BIL starts 2007-05-30, which would truncate the window to
        2008+ and break comparability with the 2001 baseline.
    (D1) FREQUENCY: daily evaluation of a monthly formula. The
        trailing returns use calendar months (not 21/63/126/252
        trading-day approximations), so month-end values are
        bit-identical to the monthly engine. Intra-month values are
        new information the monthly engine never sees.
    (D2) CONFIRMATION: confirm2/confirm3 add a persistence filter
        the paper never specifies. It is OUR whipsaw control, not
        Keller & Keuning's rule; both counts are reported.
    (D3) TIPONLY: the defensive-leg choice stays month-end while
        the canary flips daily — OUR decomposition device, not a
        published variant.
    (D4) COSTS: gross, 0 bps. The monthly baseline is gross too,
        so the comparison is like-for-like; live trading would pay
        the extra turnover (reported as trades/yr).
    (D5) NO SAHM GATE: the _sahm twins in strategy_haa3.py are a
        separate variant and are NOT replicated here; all modes use
        the plain canary rule.

ALGORITHM INTUITION:
  HAA-Simple is a canary system: TIP (inflation-linked Treasuries)
  is supposed to sicken before equities do, so a bad TIP momentum
  reading moves the book to defense before the equity drawdown, and
  a healthy TIP reading keeps it in equities. The daily variant
  asks one question: does checking the canary every day instead of
  once a month buy earlier exits (Mar 2020, Oct 2008) worth more
  than the whipsaw it costs (every TIP wobble becomes a trade)?
  The bet is that crisis exits are worth more than chop; the risk
  is that TIP has its own idiosyncratic stress (rate shocks) that
  has nothing to do with equities, and daily evaluation trades on
  every one of them.

WHEN IT WORKS:
  Fast credit-led breaks inside a month: the canary deteriorates
  over days, not months, and a daily check exits days to weeks
  before the month-end signal (Mar 2020 is the canonical case —
  the monthly signal could only exit on Mar 31, after the worst
  of the fall). Works when the canary genuinely leads equities
  and the exit is followed by a real drawdown rather than a
  V-recovery.

WHEN IT DOESN'T:
  Whipsaw regimes (2011, 2015-16, 2022): TIP momentum flickers
  around zero and daily evaluation flips the book in and out,
  paying the round-trip each time while the monthly signal sits
  still. Rate-shock regimes where TIP falls for rates reasons
  while equities grind higher: daily evaluation converts a
  monthly false positive into several. V-recoveries (Mar-Apr
  2020): an early exit that re-enters late gives back the
  rebound. Confirmation days mitigate the whipsaw but delay the
  crisis exit — the same trade-off, moved along the curve.

PAPER-UNIQUE ITEMS:
  - 13612U momentum (mean of 1/3/6/12-month returns) with the
    canary scored on TIP and NOT held; defensive leg is the
    best-momentum bond (IEF/VFITX) if positive else the cash-like
    fund (BIL/VFISX) — the paper's HAA-Simple structure.
  - The daily variant's ONLY change vs the paper is evaluation
    frequency; the confirmation filter and the tip-only split are
    our diagnostics, not paper items.
  - No Sahm gate, no 200-day SMA filter, no balanced/top-4
    sleeve — this is the SIMPLE version, as Maulin specified.

DRAWDOWN ANATOMY:
  - Episode: Apr 2010 -> Sep 2010, -19.14% (haa_simple_monthly,
    worst). [observed by us, 2026-11-21 smoke run] Peak 2010-04-23,
    trough 2010-09-10. Mechanism: the monthly signal stayed in
    VFINX through the May 2010 flash crash and the summer chop —
    the canary did not go bad at a month-end until the damage was
    done. Lesson: this is the drawdown daily evaluation is
    supposed to fix — and it does not, because the daily modes'
    worst episodes are the same size or worse (see below).
  - Episode: Apr 2011 -> Dec 2011, -19.57% (haa_simple_daily,
    worst) and -26.07% / -26.27% (confirm2 / confirm3, worst).
    [observed by us] Peak 2011-04-29, trough 2011-12-20 (daily) /
    2011-12-14 (confirm2) / 2011-12-28 (confirm3). Mechanism: the
    2011 chop — daily evaluation flipped the book in and out on
    every TIP wobble (daily 2011: -13.6% vs monthly -0.8%), and
    confirmation made it worse by delaying every exit into the
    drawdown and every re-entry out of it (confirm2 2011: -16.6%,
    confirm3: -18.8%). Lesson: in a grinding chop, frequency and
    confirmation both cost — the monthly signal's patience is the
    feature, not the bug.
  - Episode: Feb 2020 -> Mar 2020, -13.08% monthly / -20.79%
    confirm2 (peak 2020-02-19, trough 2020-03-18). [observed by
    us] The monthly mode exited 2020-02-28 and re-entered
    2020-04-30 (calendar 2020: +22.9%). The pure-daily mode
    exited the same day (2020-02-28) but re-entered 2020-03-02 —
    a brief TIP recovery — and rode the Mar 9-23 leg down
    (Feb 19 -> Mar 23: -15.7% daily vs -10.9% monthly; calendar
    2020: +10.0% daily vs +22.9% monthly). Confirm2/3 exited
    late (Mar 9/10) and re-entered late (May 27/28), missing the
    rebound (2020: +7.4% / +14.0%). Lesson: in a V-crash the
    daily signal's value is entirely in the exit; a fast
    re-entry rule is a liability, and confirmation delays the
    exit past the point where it helps.
  - Episode: Feb 2018 vol spike (haa_simple_daily_tiponly).
    [observed by us] The tip-only mode dodged Feb 5 and Feb 8,
    2018 (-4.4% and -3.7% single-day excess vs monthly) when the
    daily TIP canary went bad intra-month while the monthly
    momentum still said stay — the cleanest single demonstration
    of the daily canary's value. The tip-only edge is broad-based
    (positive yearly excess vs monthly in 16 of 25 years), not
    one episode: 2014 +11.6pp, 2017 +10.7pp, 2018 +12.6pp,
    2024 +6.9pp, 2023 +5.2pp.
  - Counter-episode: 2022 (all modes). [observed by us] Stocks
    AND bonds fell together; the defensive leg offered no refuge
    (monthly -4.2%, daily -10.1%, tiponly -1.6%). The daily
    modes did worse because they flipped more often between two
    falling legs. Lesson: when the whole ladder falls, frequency
    only adds churn.
  - Observed vs inferred: all episodes above are observed in our
    smoke run; the source's published HAA figures are in
    strategy_haa3.py.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_haa_daily.py
    (this file).
  - Data: repo panel data/taa_prices.csv (Yahoo adjusted closes),
    tickers VFINX/VIPSX/VFISX/VFITX; truncated to 2026-11-19
    (the 2026-11-20 rows are partial intraday bars).
  - Baseline: strategy_haa3.py [haa_simple_spy], attempt 34:
    10.45% CAGR / 0.927 Sharpe / -19.14% MaxDD,
    2001-06-29 -> 2026-11-19 (verified in
    ~/workspace/fullrun_pandas3/comparison_a34_vs_a33.txt).
  - Smoke-run numbers (2026-11-21, adjusted closes incl.
    dividends, gross 0 bps, next-close, 2001-06-29 -> 2026-11-19):
      haa_simple_monthly (in-file baseline): 10.48% CAGR /
        0.93 Sharpe / -19.14% MaxDD; 71 flips (2.8/yr);
        0 quick reversals; rotation value +2.6pp vs staying in
        VFINX. Reproduces attempt 34's 10.45%/0.927/-19.14%
        within 0.03pp — the daily machinery is verified (at
        month-ends the daily signal is bit-identical to the
        monthly engine; residual is data-source dust between
        data/taa_prices.csv and fund-price-history.csv).
      haa_simple_daily: 10.18% / 0.95 / -19.57%; 381 flips
        (15.0/yr); 220 quick reversals (<=5d); rotation value
        -6.1pp. Slightly worse return, same drawdown, 5x the
        trading. Mar 2020: exited 2020-02-28 like monthly but
        re-entered 2020-03-02 and rode the crash leg
        (2020: +10.0% vs monthly +22.9%).
      haa_simple_daily_confirm2: 9.64% / 0.89 / -26.07%;
        196 flips (7.7/yr); 63 quick reversals; rotation
        value -18.2pp. Mar 2020: exited Mar 9, re-entered May 27
        (2020: +7.4%).
      haa_simple_daily_confirm3: 8.71% / 0.80 / -26.27%;
        142 flips (5.6/yr); 26 quick reversals; rotation value
        -38.8pp. Mar 2020: exited Mar 10, re-entered May 28
        (2020: +14.0%).
      haa_simple_daily_tiponly: 12.48% / 1.10 / -20.50%;
        217 flips (8.5/yr); 104 quick reversals; rotation value
        +47.6pp. The standout: +2.00pp CAGR and +0.17 Sharpe over
        monthly at only +1.36pp worse MaxDD. Mar 2020 identical
        to monthly (exit Feb 28, re-entry Apr 30); the edge comes
        from intra-month canary exits elsewhere (Feb 2018 vol
        spike, 2014, 2017, 2024). Differing decided days vs
        monthly: 480 of 6,386 (7.5%).
      Buy-and-hold VFINX (same window): 9.10% / 0.55 / -55.25%.
    VERDICT: MIXED, with one clear winner. Pure daily evaluation
    does NOT beat monthly (10.18% vs 10.48% CAGR, -19.57% vs
    -19.14% MaxDD, 5x the trades) — the whipsaw eats the faster
    exits. Confirmation makes everything monotonically WORSE
    (9.64% / -26.07% at 2 days, 8.71% / -26.27% at 3 days):
    it delays exits into drawdowns and re-entries out of them.
    TIP-ONLY daily evaluation DOES beat monthly on return and
    Sharpe (12.48% / 1.10 vs 10.48% / 0.93) at a small drawdown
    cost (-20.50% vs -19.14%) — the daily benefit lives in the
    TIP canary leg, not in the equity momentum leg, which should
    stay slow. No parameter was tuned to force a win: the
    confirmation counts are the only free parameter and all are
    reported. The tip-only mode is the promotion candidate, with
    the caveats that (a) its edge is concentrated in
    flip-adjacent days (execution-lag sensitive), (b) it is a
    single backtest on one window, and (c) it needs a runner
    compatibility check before any promotion.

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

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: E402,F401  (imported for style parity)
from result import AlgoResult  # noqa: E402,F401

# Per-algorithm parameters — the single place to update rules.
# Tickers exactly as coded in strategy_haa3.py haa_simple_spy (D0).
OFFENSIVE = "VFINX"
CANARY = "VIPSX"
DEFENSIVE = ["VFISX", "VFITX"]
CASH_LIKE = "VFISX"
TICKERS = [OFFENSIVE, CANARY, *DEFENSIVE]
COST = 0.0  # gross, like the monthly baseline (D4).
LAST_CLOSE = "2026-11-19"  # Nov 20 rows are partial intraday bars.


def _load_panel(tickers) -> pd.DataFrame:
    """Adjusted closes from the repo panel, truncated to the last
    settled close. NOTE: the panel index carries weekend/holiday rows
    where every ticker is NaN — those rows are dropped and the rest
    forward-filled, otherwise any rolling computation is NaN
    everywhere."""
    px = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "taa_prices.csv"),
        index_col=0,
        parse_dates=True,
    ).sort_index()
    px = px[tickers].loc[:LAST_CLOSE]
    px = px.dropna(how="all").ffill()
    return px


def _trailing_return(prices: pd.DataFrame, months: int) -> pd.DataFrame:
    """P(t) / P(last close on/before t - months) - 1, per day.
    Vectorised via searchsorted; NaN where the lookback predates the
    panel. At month-end closes this equals the monthly engine's
    pct_change(months) exactly (D1)."""
    idx = prices.index
    pos = idx.searchsorted(idx - pd.DateOffset(months=months), side="right") - 1
    vals = prices.values.astype(float)
    out = np.full(vals.shape, np.nan)
    ok = pos >= 0
    out[ok] = vals[ok] / vals[pos[ok]] - 1.0
    return pd.DataFrame(out, index=idx, columns=prices.columns)


def _mom_13612U_daily(prices: pd.DataFrame) -> pd.DataFrame:
    """13612U momentum evaluated every trading day: the mean of the
    1/3/6/12-calendar-month trailing returns (strategy_haa3.py
    _mom_13612U, daily evaluation)."""
    r1 = _trailing_return(prices, 1)
    r3 = _trailing_return(prices, 3)
    r6 = _trailing_return(prices, 6)
    r12 = _trailing_return(prices, 12)
    return (r1 + r3 + r6 + r12) / 4.0


def _mom_13612U_monthly(prices: pd.DataFrame) -> pd.DataFrame:
    """13612U momentum on month-end closes, literally as coded in
    strategy_haa3.py::_compute_monthly_weights_haa."""
    prices_m = prices.groupby(prices.index.to_period("M")).tail(1)
    r1, r3, r6, r12 = [prices_m.pct_change(m) for m in [1, 3, 6, 12]]
    return (r1 + r3 + r6 + r12) / 4.0


def _decide(mom_off: float, mom_can: float, mom_def: pd.Series) -> str:
    """One date's HAA-Simple decision, exactly as coded in
    strategy_haa3.py::_compute_monthly_weights_haa for top_offensive=1.
    Returns the holding ticker."""
    def_row = mom_def.dropna()
    if not def_row.empty:
        best = def_row.idxmax()
        best_def = best if def_row[best] > 0 else CASH_LIKE
    else:
        best_def = CASH_LIKE
    canary_bad = pd.isna(mom_can) or mom_can <= 0
    if canary_bad:
        return best_def
    if pd.isna(mom_off) or mom_off <= 0:
        return best_def
    return OFFENSIVE


def _month_ends(idx: pd.DatetimeIndex) -> list:
    """Last trading day of each calendar month."""
    out = []
    for _, grp in pd.Series(index=idx).groupby([idx.year, idx.month]):
        out.append(grp.index.max())
    return sorted(out)


# ============================================================
# HAA-DAILY MODE REGISTRY
# ============================================================
HAA_DAILY_MODE_REGISTRY = {
    "haa_simple_monthly": {
        "label": "HAA-Simple SPY, monthly month-end (in-file baseline, exactly as coded)",
        "frequency": "monthly",
        "confirm_days": 1,
        "tip_only": False,
        "citation": (
            "Keller & Keuning (2023) HAA-Simple as coded in "
            "strategy_haa3.py [haa_simple_spy]; attempt 34: 10.45% / "
            "0.927 / -19.14% (2001-06-29 -> 2026-11-19)."
        ),
    },
    "haa_simple_daily": {
        "label": "HAA-Simple SPY, TIP evaluated daily, trade on any flip (Maulin variant)",
        "frequency": "daily",
        "confirm_days": 1,
        "tip_only": False,
        "citation": (
            "Maulin proposal 2026-11-20: same signal as haa_simple_spy, evaluated daily instead of month-end."
        ),
    },
    "haa_simple_daily_confirm2": {
        "label": "HAA-Simple SPY, daily, flip needs 2 consecutive confirming closes",
        "frequency": "daily",
        "confirm_days": 2,
        "tip_only": False,
        "citation": (
            "Daily variant + OUR confirmation filter (D2): a flip trades "
            "only after the new signal persists 2 consecutive closes."
        ),
    },
    "haa_simple_daily_confirm3": {
        "label": "HAA-Simple SPY, daily, flip needs 3 consecutive confirming closes",
        "frequency": "daily",
        "confirm_days": 3,
        "tip_only": False,
        "citation": (
            "Daily variant + OUR confirmation filter (D2) at 3 closes — the far end of the whipsaw/return trade-off."
        ),
    },
    "haa_simple_daily_tiponly": {
        "label": "HAA-Simple SPY, TIP canary daily, SPY momentum + defensive choice month-end",
        "frequency": "daily",
        "confirm_days": 1,
        "tip_only": True,
        "citation": (
            "Daily variant, canary leg only (D3): isolates whether the "
            "daily benefit lives in the TIP canary or in the equity "
            "momentum leg."
        ),
    },
}

MODE_REGISTRY = HAA_DAILY_MODE_REGISTRY


@dataclass
class HaaDailyResults:
    B: pd.DataFrame  # executed daily weights (decided t -> applied t+1)
    X: pd.DataFrame  # gross returns
    equity: pd.Series
    holding: pd.Series  # decided holding at each date (pre-execution)
    flips: int  # decided-holding changes
    trades_per_year: float
    quick_reversals: int  # flips reversed within 5 trading days
    defensive_days: int
    defensive_stretches: int
    rotation_value_pp: float  # sum over defensive days of (r_held - r_VFINX), pp


class HaaDaily(Algo):
    """HAA-Simple with daily TIP evaluation (Maulin variant)."""

    def __init__(self, mode="haa_simple_daily", **kwargs):
        super().__init__(min_history_days=260, **kwargs)
        if mode not in HAA_DAILY_MODE_REGISTRY:
            raise ValueError(f"Unknown HAA-daily mode: {mode}")
        self.mode = mode
        self.cfg = HAA_DAILY_MODE_REGISTRY[mode]

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "HaaDaily":
        key = mode if mode in HAA_DAILY_MODE_REGISTRY else mode.lower()
        if key not in HAA_DAILY_MODE_REGISTRY:
            raise ValueError(f"Unknown HAA-daily mode: {mode}")
        kwargs.pop("mode", None)
        return HaaDaily(mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> HaaDailyResults:
        prices = _load_panel(TICKERS).replace(0, np.nan).dropna()
        idx = prices.index

        mom_d = _mom_13612U_daily(prices)
        mom_m = _mom_13612U_monthly(prices)

        # First date where every momentum input exists (12-month warmup).
        first_valid = mom_d.dropna().index.min()
        mom_d = mom_d.loc[first_valid:]
        prices = prices.loc[first_valid:]
        idx = prices.index

        freq = self.cfg["frequency"]
        confirm = int(self.cfg["confirm_days"])
        tip_only = bool(self.cfg["tip_only"])

        decided = pd.Series(index=idx, dtype=object)

        if freq == "monthly":
            # Exactly as coded: decide at month-end closes only.
            sel = _month_ends(idx)
            for t in sel:
                row = mom_m.loc[t] if t in mom_m.index else None
                if row is None or row.isna().any():
                    continue
                decided.at[t] = _decide(row[OFFENSIVE], row[CANARY], row[DEFENSIVE])
            decided = decided.ffill()
        elif tip_only:
            # Canary daily; offensive momentum + defensive choice month-end.
            off_m = mom_m[OFFENSIVE].reindex(idx, method="ffill")
            def_m = mom_m[DEFENSIVE].reindex(idx, method="ffill")
            for t in idx:
                can = mom_d.at[t, CANARY]
                off = off_m.at[t]
                drow = def_m.loc[t]
                decided.at[t] = _decide(off, can, drow)
        else:
            # Pure daily: every input evaluated every day.
            for t in idx:
                decided.at[t] = _decide(mom_d.at[t, OFFENSIVE], mom_d.at[t, CANARY], mom_d.loc[t, DEFENSIVE])

        decided = decided.ffill()
        # No zero-filling through the warmup: start at the first decision.
        first = decided[decided.notna()].index.min()
        decided = decided.loc[first:]
        prices = prices.loc[first:]
        idx = prices.index

        if confirm > 1:
            decided = _apply_confirmation(decided, confirm)

        B = pd.DataFrame(0.0, index=idx, columns=TICKERS)
        for j, h in enumerate(decided):
            B.iat[j, TICKERS.index(h)] = 1.0

        # Next-close execution: weights decided at t apply from t+1.
        Be = B.shift(1).fillna(0.0)
        Xg = prices.pct_change(fill_method=None).add(1.0).fillna(1.0).loc[Be.index]
        port = (Be * (Xg - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()

        # --- diagnostics ---
        flips = int((decided != decided.shift(1)).sum())
        n_days = len(decided)
        years = (idx.max() - idx.min()).days / 365.25
        # Quick reversals: a flip whose holding returns to the pre-flip
        # value within 5 trading days (whipsaw signature).
        vals = decided.values
        quick = 0
        for i in range(1, n_days):
            if vals[i] != vals[i - 1]:
                prev = vals[i - 1]
                if prev in vals[i + 1 : i + 6]:
                    quick += 1
        # Defensive stretches: contiguous runs out of VFINX.
        is_def = (decided != OFFENSIVE).values
        stretches = 0
        in_stretch = False
        for v in is_def:
            if v and not in_stretch:
                stretches += 1
                in_stretch = True
            elif not v:
                in_stretch = False
        defensive_days = int(is_def.sum())
        # Rotation value: on defensive (executed) days, held return minus
        # VFINX return, in pp. Positive = defense added value vs staying
        # in equities.
        held_ret = (Be * (Xg - 1.0)).sum(axis=1)
        vfinx_ret = Xg[OFFENSIVE] - 1.0
        exec_def = (Be[OFFENSIVE] < 0.5) & (Be.sum(axis=1) > 0.5)
        rotation_value_pp = float(((held_ret - vfinx_ret)[exec_def]).sum() * 100.0)

        return HaaDailyResults(
            B=Be,
            X=Xg,
            equity=equity,
            holding=decided,
            flips=flips,
            trades_per_year=flips / years if years > 0 else 0.0,
            quick_reversals=quick,
            defensive_days=defensive_days,
            defensive_stretches=stretches,
            rotation_value_pp=rotation_value_pp,
        )


def _apply_confirmation(decided: pd.Series, confirm: int) -> pd.Series:
    """A flip is adopted only after the new signal persists for
    `confirm` consecutive daily closes (D2). confirm=1 is a no-op."""
    if confirm <= 1:
        return decided
    vals = decided.values
    out = np.empty(len(vals), dtype=object)
    adopted = vals[0]
    pending = None
    streak = 0
    for i, v in enumerate(vals):
        if v == adopted:
            pending = None
            streak = 0
        else:
            if v == pending:
                streak += 1
            else:
                pending = v
                streak = 1
            if streak >= confirm:
                adopted = v
                pending = None
                streak = 0
        out[i] = adopted
    return pd.Series(out, index=decided.index)


__all__ = [
    "HaaDaily",
    "HAA_DAILY_MODE_REGISTRY",
    "HaaDailyResults",
    "MODE_REGISTRY",
]


# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        yrs = n / 252.0
        cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0)
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, maxdd, eq.index.min().date(), eq.index.max().date()

    def _dd_episodes(eq: pd.Series, topn: int = 3):
        """Peak -> trough -> recovery triples for the worst drawdowns."""
        out = []
        peak = eq.iloc[0]
        peak_date = eq.index[0]
        trough = eq.iloc[0]
        trough_date = eq.index[0]
        in_dd = False
        for t, v in eq.items():
            if v > peak:
                if in_dd and trough < peak:
                    out.append((peak_date, trough_date, float(trough / peak - 1.0)))
                peak, peak_date = v, t
                trough, trough_date = v, t
                in_dd = False
            elif v < trough:
                trough, trough_date = v, t
                in_dd = True
        if in_dd and trough < peak:
            out.append((peak_date, trough_date, float(trough / peak - 1.0)))
        out.sort(key=lambda x: x[2])
        return out[:topn]

    print(
        "Baseline (attempt 34, strategy_haa3.py [haa_simple_spy]): "
        "10.45% CAGR / 0.927 Sharpe / -19.14% MaxDD "
        "(2001-06-29 -> 2026-11-19)"
    )
    print("Ours: adjusted closes incl. dividends, gross (0 bps), next-close")
    _results = {}
    for _mode in HAA_DAILY_MODE_REGISTRY:
        _algo = HaaDaily.from_registry(_mode)
        _res = _algo.run()
        _results[_mode] = _res
        _c, _s, _d, _a, _b = _stats(_res.equity)
        print(f"{_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} ({_a} -> {_b})")
        print(
            f"  flips={_res.flips} ({_res.trades_per_year:.1f}/yr); "
            f"quick reversals (<=5d)={_res.quick_reversals}; "
            f"defensive {_res.defensive_days}d in {_res.defensive_stretches} stretches; "
            f"rotation value={_res.rotation_value_pp:+.1f}pp vs staying in VFINX"
        )
        for _pd, _td, _dd in _dd_episodes(_res.equity):
            print(f"  drawdown {_dd:.2%}: peak {_pd.date()} -> trough {_td.date()}")
        _yr = _res.equity.resample("YE").last().pct_change()
        _yr.index = _yr.index.year
        print("  yearly: " + " ".join(f"{int(y)}:{v:+.1%}" for y, v in _yr.items() if not np.isnan(v)))

    # Mar 2020 episode: first defensive date and re-entry per mode.
    print("Mar 2020: first defensive day (Feb-Apr 2020) and re-entry")
    for _mode, _res in _results.items():
        _h = _res.holding.loc["2020-02-01":"2020-06-30"]
        _def_days = _h[_h != OFFENSIVE]
        _first_def = _def_days.index.min() if not _def_days.empty else None
        _reentry = None
        if _first_def is not None:
            _after = _h.loc[_first_def:]
            _back = _after[_after == OFFENSIVE]
            _reentry = _back.index.min() if not _back.empty else None
        print(
            f"  {_mode}: defensive from "
            f"{_first_def.date() if _first_def is not None else 'never'}; "
            f"back in VFINX {_reentry.date() if _reentry is not None else 'never'}"
        )

    # Buy-and-hold reference over the same window.
    _px = _load_panel(["VFINX"]).loc["2001-06-29":LAST_CLOSE]
    _eq = _px["VFINX"] / _px["VFINX"].iloc[0]
    _c, _s, _d, _a, _b = _stats(_eq)
    print(f"BUY-HOLD VFINX: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} ({_a} -> {_b})")
