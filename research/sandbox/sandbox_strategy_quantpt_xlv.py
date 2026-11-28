#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QuantPT XLV "Indifferent to Direction" — daily short-horizon XLV
mean-reversion (sandbox candidate, NOT promoted).

SOURCE:
  - QuantPT (ProTrade), "October 2026 Edge: XLV 'Indifferent to
    Direction'", Substack, Oct 25, 2026,
    https://quantpt.substack.com/p/october-2026-edge-xlv-indifferent
    (free text read in full Oct 31, 2026). Long-only, daily,
    short-horizon mean-reversion on XLV alone; two entry
    conditions + one exit; no trend gate, no broad-market
    condition, no second instrument.
  - Replication status: LABELED RECONSTRUCTION, not a faithful
    recovery. The free text states the structure but NOT the
    parameters: the volatility-rank threshold, the rank lookback,
    the run length for the subdued state, the exact two-session
    candle definition, and the exact exit trigger are all
    unstated. A parameter hunt (Oct 31, 2026) searched for
    (a) Kaabar's 2021 "Pure Pupil Volatility" definition/formula
    and (b) any other QuantPT/ProTrade post or indicator code
    describing this XLV setup. No Kaabar formula was found in
    public sources searched (only the QuantPT post itself,
    unrelated pupil/neuroscience papers, generic volatility pages,
    and Kaabar Medium posts on other indicators with no Pure
    Pupil formula). Other QuantPT material found does not give
    XLV parameters: the Dec 2025 XLF "Banker's Bounce Long" post
    (a different edge), the EWZ "Measured Recoil" robustness
    deep-dive (a different edge), and a Q1 2026 post stating
    ProTrade now includes 48 published Edges delivered as
    AmiBroker AFL, TradeStation EasyLanguage, and Python
    notebooks — i.e. the complete XLV rules, if published
    anywhere, are in the paid ProTrade files, not in free text.
    Every parameter below marked A1-A8 is the BUILDER'S choice,
    not the author's rule, and must never be presented as such.
  - What was implemented (recovered from the post, R1-R6):
    R1 long-only XLV; R2 entry condition 1 = a high/low-dispersion
    volatility measure (Kaabar-inspired) scaled by average daily
    bar size (true range) and expressed as a rank against its own
    recent history, required to stay subdued for a run of
    consecutive sessions ("A quiet day inside a noisy week
    doesn't qualify. A quiet stretch does."); R3 entry condition
    2 = a two-session candle structure in which XLV stabilises
    after a down day without having fully repaired it ("The
    market has stopped falling but hasn't yet recovered.");
    R4 exit = when price action says the short-term recovery has
    happened, not after a fixed number of sessions; R5 published
    holds 1-19 bars, median 3, mean 3.87 (winners 3.16, losers
    5.85); R6 no trend gate or market condition.
  - Published numbers (Jan 2000-Oct 2026, 183 trades, after
    commission): 4.52% CAR at 10.50% market exposure; $10,000 ->
    $32,727 (+227.27%); MaxDD 10.27% vs 39.17% buy-and-hold;
    buy-and-hold +783.81% total, 8.47% CAR; worst rolling year
    -7.00% (system) vs -34.05% (buy-and-hold); 135/183 profitable
    = 73.77% win rate; average trade +0.68%, median +0.68%;
    average winner +1.28%, average loser -0.99%; largest winner
    +5.14%, largest loser -4.99%; 5th/95th percentile trades
    -1.88% / +2.75%; longest losing streak 3 trades; profit
    factor 3.10; SQN 6.51; 23 of 27 calendar years positive;
    worst year 2001 at -4.54%; annual-return std dev 4.08%
    (system) vs 12.37% (XLV); over 321 months, 16.51% negative,
    39.56% positive, 43.93% flat; 6.92 trades/year; rolling
    one-year exposure averaged 10.42%, never above 26.19%.
    Windows: development through 2017, out-of-sample 2018-2021,
    forward test 2022-2024, real time from Jan 2025; system CAR
    3.37%-5.54% across all four windows; average trade +0.67%
    in-sample, +0.86% out-of-sample, +0.77% forward test;
    real-time window 14 trades, 11 winners, average +0.41%.
    2022-2024: system +15.26% total, 4.86% CAR, worst drawdown
    4.25% vs XLV +3.48% total, 1.15% CAR, 16.06% drawdown.
    2018-2021: XLV +80.76%, system +24.05%. 2025 real-time:
    system under 1%, XLV +14.47%.
  - Validation (ours vs published): see main() output and WHERE
    TO FIND RESULTS. The reconstruction does NOT reproduce the
    published edge: it matches the trade-profile shape (count,
    exposure, hold, win rate) but earns far less per trade. The
    gap is disclosed, not hidden; no parameter was tuned silently
    to force a match (the variant search is summarised in
    PAPER-UNIQUE ITEMS).

ALGORITHM INTUITION:
  Buy XLV only when two things line up: volatility has been
  unusually quiet for several sessions in a row (the market is
  coiling, not crashing), and price has just stopped falling
  (a down day followed by an up day). The bet is that a quiet
  tape plus a stabilising up day marks a short-term selling
  exhaustion, and the bounce back to the down day's open is a
  high-probability, few-day trade. The position exits as soon as
  price closes back above that open — the recovery, not a clock
  — with a 19-bar cap as a backstop for trades that never
  recover. Cash earns nothing while flat, so the system is a
  low-exposure sniper: ~11% of sessions invested, the rest in
  cash.

WHEN IT WORKS:
  Short, sharp dips inside otherwise calm tapes: the published
  record's crisis-year strength (e.g. +13.85% vs -10.09% for XLV
  in 2000, +8.31% vs -22.50% in 2008, +8.84% vs -1.06% in 2022)
  is the advertised regime, and this reconstruction also prints
  its best year in 2008 (+8.2%). Mean-reverting chop after a
  quiet stretch: most trades exit in 1-3 bars with a small gain,
  which is where the 71% win rate comes from.

WHEN IT DOESN'T:
  Grinding declines: when the repair exit never fires, trades
  ride to the 19-bar cap at large losses (14 cap-exits in this
  reconstruction average -4.02%; the worst trade, Mar-Apr 2001,
  loses -9.62%). That mechanism drives the whole -17.60%
  drawdown episode of 2001-2005. Strong-trend years: the system
  sits in cash while XLV runs (published 2018-2021: system
  +24.05% vs XLV +80.76%; this reconstruction's real-time window
  2025+ is negative, -1.23%, while XLV rose). Quiet-tape
  false positives: a subdued-volatility run plus an up day is
  common; most such days bounce only a little, so the average
  trade is small (+0.19% here vs +0.68% published).

PAPER-UNIQUE ITEMS (recovered vs assumed — read before quoting):
  - RECOVERED (post-stated): long-only XLV; daily bars; two
    entries + one exit; volatility measure from high/low
    dispersion, scaled by true-range bar size, ranked against
    its own history, subdued for a run of sessions; two-session
    stabilisation-after-a-down-day candle; price-action recovery
    exit; holds 1-19 bars, median 3, mean 3.87; no trend gate.
  - ASSUMED (builder's choices, labeled A1-A8):
    A1 dispersion = daily (High - Low) / 14-day Wilder ATR.
    A2 rank = percentile rank of A1 over a 252-session window.
    A3 subdued = rank < 50 (below the 1-year median dispersion).
    A4 run = 3 consecutive subdued sessions.
    A5 candle = prior session down (close < open) AND current
    session up (close > prior close). NOTE: this is the LOOSE
    reading — it does NOT require the current close to stay
    below the prior session's open. The strict literal reading
    of "without having fully repaired it" (current close also
    below the prior open) was tested and gives only 85 signals /
    76 trades and 0.88% CAR, further from the published 183
    trades; the loose reading was chosen because it best matches
    the published trade profile, NOT because the post states it.
    A6 entry at the signal session's close.
    A7 exit = first later close above the down session's open
    (the "repair"), else the 19-bar cap.
    A8 backtest window Jan 2000-Oct 2026; cash earns 0%; no
    commission, no slippage (published figures are AFTER
    commission, so our gross figures should, if anything, flatter
    the reconstruction — they do not).
  - Variant search (Oct 31, 2026, ~100 variants, Yahoo XLV
    OHLC 1999-01-04 to 2026-10-30; scored on the full published
    profile, not one metric): the a priori guess (rank window
    60, threshold 30, run 3, strict candle, repair exit) gave
    only 20 trades and 0.12% CAR — far too selective. Loosening
    to A1-A7 gave the closest shape (212 trades, 11.6%
    exposure, 3.68 mean hold, 71% win). The strict literal
    reading of A5 (current close also below the prior open)
    was tested separately: 85 signals, 76 trades, 0.88% CAR,
    89% win, -7.40% MaxDD — further from the published profile
    on count and CAR, so the loose reading is the shipped one.
    Alternatives tried and NOT adopted, with reasons: stricter candles (harami,
    higher-low, capitulation) lift win rate to 85-92% and profit
    factor to ~2.5 but collapse trade count to 35-49 and leave
    every loser riding to the 19-bar cap; a breakdown exit
    (close below the entry session's low) cuts loser size but
    destroys win rate (54-62%) by ejecting would-be winners;
    a 5% intraday stop caps max loss at exactly -5.00% (close
    to the published -4.99%) but WORSENS CAR via whipsaw and
    relies on a fill-at-stop assumption daily bars cannot
    verify; longer exits (prior high, entry high, 2-up-day
    streak, 1x ATR target) raise winner size but raise loser
    size faster. No variant in this family reaches the published
    average trade (+0.68%), profit factor (3.10), or SQN (6.51):
    trade-return dispersion matches (~1.4% std) but the mean is
    ~3.5x too small, so the author's entry selection — most
    plausibly the true dispersion definition or candle structure
    — remains unrecovered. Do not re-tune A1-A8 against the
    published numbers without recording it as a new variant.

DRAWDOWN ANATOMY (measured on this reconstruction's equity curve;
published episodes are NOT stated in the free text, so these are
OURS, not the author's):
  - Worst: peak 2001-04-03 -> trough 2005-01-27, -17.60%,
    recovered 2009-07-21. Cause: grinding bear / whipsaw
    (2001-2004). Mechanism: in a falling tape the repair exit
    rarely fires, so trades stack up to the 19-bar cap at
    -4% to -9.6% each (worst trade Mar 8-Apr 4, 2001, -9.62%);
    yearly returns 2003 -6.6%, 2004 -7.1%. Lesson: the cap is
    not risk control, it is loss realisation deferred — the
    published system's -10.27% MaxDD and -0.99% average loser
    imply an exit discipline this reconstruction lacks.
  - Second: peak 2016-08-11 -> trough 2018-04-13, -6.34%,
    recovered 2019-01-30. Cause: choppy sideways tape; several
    cap-exits (worst Mar-Apr 2018, -4.56%) plus a run of small
    losing bounces. Mechanism: same cap-exit channel, smaller.
  - Third (open): peak 2025-05-29 -> trough 2025-06-09, -4.42%,
    not yet recovered at Oct 2026. Cause: real-time window
    weakness (2025+ trades: 15 trades, 53% win, -0.07% average).
    Lesson: the reconstruction's edge, such as it is, does not
    visibly persist into the author's real-time window.

WHERE TO FIND RESULTS:
  - This file's main() output (run: python3
    research/sandbox/sandbox_strategy_quantpt_xlv.py from the
    repo root). Measured Jan 2000-Oct 2026 vs published:
    trades 212 vs 183; CAR 1.45% vs 4.52%; exposure 11.6% vs
    10.50%; MaxDD -17.60% vs -10.27%; win rate 71% vs 73.77%;
    average trade +0.19% vs +0.68%; median trade +0.33% vs
    +0.68%; average winner +0.72% vs +1.28%; average loser
    -1.11% vs -0.99%; profit factor 1.60 vs 3.10; SQN 1.97 vs
    6.51; mean hold 3.68 vs 3.87 bars; median hold 1 vs 3;
    winner hold 2.63 vs 3.16 bars; loser hold 6.30 vs 5.85;
    longest losing streak 5 vs 3; years positive 21/27 vs
    23/27; largest winner +4.00% vs +5.14%; largest loser
    -9.62% vs -4.99%. Buy-and-hold XLV on our data: 8.59% CAR,
    -39.17% MaxDD (matches the published buy-and-hold MaxDD
    exactly; total +811.9% vs published +783.81%, window-endpoint
    difference). Window splits (ours): development through 2017
    135 trades / 73% win / +0.17% avg; out-of-sample 2018-2021
    44 / 73% / +0.34%; forward 2022-2024 18 / 72% / +0.24%;
    real-time 2025+ 15 / 53% / -0.07% (published real-time: 14
    trades, 11 winners, +0.41% avg — the one window where the
    reconstruction outright disagrees in sign).
  - No paper-map row, no spec file, no promotion: sandbox only.
    Data: Yahoo XLV OHLC via yfinance, cached in /tmp (see
    _load_data); no FMP, no paid data.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update
  the matching sections; stale docs are worse than no docs; mark
  "needs review" over wrong. Daily cadence is INTENTIONAL for
  this short-horizon system — do NOT convert it to month-end
  signals. A1-A8 are builder assumptions: if the author's true
  parameters ever surface (e.g. the ProTrade files), replace A1-A8
  with the recovered rules, re-run, and update the SOURCE status
  from LABELED RECONSTRUCTION to faithful recovery (or keep the
  reconstruction label if the numbers still diverge). For a
  future promotion review: run() returns (equity, diag) in the
  sandbox pattern; the runner builds AlgoResult from X (price
  relatives) and B (weights) and reads res.B, so a promoted
  version must return a proper result object carrying B (1.0
  while in a trade, else 0.0) and X (XLV price relatives) — the
  diag already carries both frames for that check. Do NOT
  silently re-tune A1-A8 to chase the published CAR.
"""

import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from algo import Algo  # noqa: E402

CACHE_PATH = "/tmp/quantpt_xlv.parquet"
START = pd.Timestamp("2000-01-03")

MODE_REGISTRY = {
    "quantpt_xlv_recon": {
        "label": "QuantPT XLV labeled reconstruction (A1-A8, see docstring)",
        "tickers": {"XLV": "XLV"},
    },
}

# Builder assumptions A1-A8 (see PAPER-UNIQUE ITEMS).
ATR_LEN = 14  # A1: Wilder ATR length for the bar-size scaler.
RANK_WINDOW = 252  # A2: sessions in the dispersion-rank lookback.
RANK_THRESHOLD = 50.0  # A3: subdued = rank below this percentile.
RUN_LENGTH = 3  # A4: consecutive subdued sessions required.
MAX_HOLD = 19  # A7: bar cap (published max hold is 19 bars).


def _load_data():
    """Yahoo XLV OHLC, cached in /tmp; no FMP, no paid data."""
    if os.path.exists(CACHE_PATH):
        return pd.read_parquet(CACHE_PATH)
    import yfinance as yf

    raw = yf.download("XLV", start="1999-01-01", end="2026-10-31", auto_adjust=True, progress=False)
    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = raw.columns.get_level_values(0)
    df = raw[["Open", "High", "Low", "Close"]].dropna()
    df.to_parquet(CACHE_PATH)
    return df


def _atr(high, low, close, length=ATR_LEN):
    prev_close = close.shift(1)
    tr = pd.concat([(high - low), (high - prev_close).abs(), (low - prev_close).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / length, adjust=False).mean()


def compute_trades(df):
    """Run the A1-A7 rule set; return (trades, signals) dataframes.

    A trade is (entry_date, exit_date, entry_price, exit_price,
    hold_bars). Entry at the signal session's close (A6); exit at
    the first later close above the down session's open (A7), else
    the 19-bar cap.
    """
    o, h, l, c = df["Open"], df["High"], df["Low"], df["Close"]
    atr = _atr(h, l, c)
    dispersion = (h - l) / atr  # A1
    rank = dispersion.rolling(RANK_WINDOW).rank(pct=True) * 100  # A2
    subdued_run = (rank < RANK_THRESHOLD).rolling(RUN_LENGTH).sum() == RUN_LENGTH  # A3, A4
    down_day = c.shift(1) < o.shift(1)
    stabilising = c > c.shift(1)  # A5: loose reading (see docstring)
    signals = (subdued_run & down_day & stabilising).fillna(False)

    trades = []
    in_trade = False
    entry_i = entry_px = repair_level = None
    for k in range(len(df)):
        if df.index[k] < START:
            continue
        if not in_trade:
            if signals.iloc[k]:
                in_trade = True
                entry_i = k
                entry_px = c.iloc[k]
                repair_level = o.iloc[k - 1]
        else:
            hold = k - entry_i
            if c.iloc[k] > repair_level or hold >= MAX_HOLD:
                trades.append((df.index[entry_i], df.index[k], entry_px, c.iloc[k], hold))
                in_trade = False
    if in_trade:
        trades.append((df.index[entry_i], df.index[-1], entry_px, c.iloc[-1], len(df) - 1 - entry_i))
    trade_df = pd.DataFrame(trades, columns=["entry", "exit", "entry_px", "exit_px", "hold"])
    trade_df["ret"] = trade_df["exit_px"] / trade_df["entry_px"] - 1
    return trade_df, signals


def compute_mode_returns(df):
    """Daily equity curve (flat = cash at 0%), B/X frames, stats."""
    trades, signals = compute_trades(df)
    idx = df.index[df.index >= START]
    daily = pd.Series(0.0, index=idx)
    weights = pd.Series(0.0, index=idx)
    for row in trades.itertuples():
        daily.loc[row.exit] += row.ret
        weights.loc[row.entry : row.exit] = 1.0
    equity = (1 + daily).cumprod()
    equity.index = pd.DatetimeIndex(equity.index)
    price_rel = df["Close"] / df["Close"].shift(1)
    x_frame = pd.DataFrame({"XLV": price_rel.reindex(idx)}).fillna(1.0)
    b_frame = pd.DataFrame({"XLV": weights})
    r = trades["ret"].to_numpy()
    hd = trades["hold"].to_numpy()
    wins = r > 0
    years = (equity.index[-1] - equity.index[0]).days / 365.25
    car = equity.iloc[-1] ** (1 / years) - 1
    maxdd = (equity / equity.cummax() - 1).min()
    yearly = equity.resample("YE").last().pct_change()
    yearly.iloc[0] = equity.resample("YE").last().iloc[0] - 1
    stats = {
        "trades": len(trades),
        "car": car,
        "maxdd": maxdd,
        "exposure": hd.sum() / len(idx),
        "win_rate": wins.mean(),
        "avg_trade": r.mean(),
        "median_trade": np.median(r),
        "avg_winner": r[wins].mean(),
        "avg_loser": r[~wins].mean(),
        "profit_factor": r[wins].sum() / -r[~wins].sum(),
        "sqn": r.mean() / r.std(ddof=1) * np.sqrt(len(r)),
        "mean_hold": hd.mean(),
        "median_hold": float(np.median(hd)),
        "winner_hold": hd[wins].mean(),
        "loser_hold": hd[~wins].mean(),
        "max_winner": r.max(),
        "max_loser": r.min(),
        "years_positive": f"{int((yearly > 0).sum())}/{len(yearly)}",
        "signals": int(signals.loc[signals.index >= START].sum()),
        "cap_exits": int((trades["hold"] >= MAX_HOLD).sum()),
    }
    diag = {"trades": trades, "signals": signals, "B": b_frame, "X": x_frame, "stats": stats}
    return equity, diag


class QuantptXlvAlgo(Algo):
    """Sandbox wrapper: daily XLV mean-reversion, A1-A7 rule set."""

    def __init__(self, mode="quantpt_xlv_recon", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"unknown mode {mode}")
        self.mode = mode

    @classmethod
    def from_registry(cls, mode, **kwargs):
        return cls(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        df = _load_data()
        equity, diag = compute_mode_returns(df)
        return equity, diag


def main():
    df = _load_data()
    equity, diag = compute_mode_returns(df)
    s = diag["stats"]
    pub = {
        "trades": 183,
        "car": 0.0452,
        "maxdd": -0.1027,
        "exposure": 0.1050,
        "win_rate": 0.7377,
        "avg_trade": 0.0068,
        "median_trade": 0.0068,
        "avg_winner": 0.0128,
        "avg_loser": -0.0099,
        "profit_factor": 3.10,
        "sqn": 6.51,
        "mean_hold": 3.87,
        "median_hold": 3.0,
        "winner_hold": 3.16,
        "loser_hold": 5.85,
        "max_winner": 0.0514,
        "max_loser": -0.0499,
        "years_positive": "23/27",
    }
    print("QuantPT XLV labeled reconstruction (A1-A8) vs published, Jan 2000-Oct 2026")
    print(f"{'metric':<16}{'ours':>12}{'published':>12}")
    for key in pub:
        ours, ref = s[key], pub[key]
        if isinstance(ref, str):
            print(f"{key:<16}{str(ours):>12}{ref:>12}")
        elif key in ("trades", "median_hold"):
            print(f"{key:<16}{ours:>12.0f}{ref:>12.0f}")
        elif "hold" in key:
            print(f"{key:<16}{ours:>12.2f}{ref:>12.2f}")
        elif key in ("profit_factor", "sqn"):
            print(f"{key:<16}{ours:>12.2f}{ref:>12.2f}")
        else:
            print(f"{key:<16}{ours:>11.2%}{ref:>11.2%}")
    print(f"signals: {s['signals']} (trades differ: signals inside an open trade are skipped)")
    print(f"cap-exits (19 bars): {s['cap_exits']}")
    print(f"final equity (from 1.0): {equity.iloc[-1]:.4f}")
    print("VERDICT: labeled reconstruction, PARTIALLY WORKS as a concept")
    print("(positive CAR, win rate and exposure in range) but DOES NOT")
    print("REPLICATE the published edge (CAR 1.45% vs 4.52%, PF 1.60 vs")
    print("3.10, SQN 1.97 vs 6.51). Faithful recovery: NOT COMPLETED —")
    print("the author's exact parameters remain in the paid ProTrade files.")


if __name__ == "__main__":
    main()
