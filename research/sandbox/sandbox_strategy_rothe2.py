#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: John Rothe, CMT, "Dynamic Sector Rotation" (SSRN 4573209,
    50 pages, posted 11 Oct 2023). Whitepaper by Riverbend Investment
    Management.
  - PDF: docs/literature/rothe_dynamic_sector_rotation_2023.pdf
    (provided by Maulin 2026-10-18; 50 pages, 4.2MB).
  - Status: LABELED RECONSTRUCTION from the full paper (v2). v1
    (sandbox_strategy_rothe.py) was built from the abstract only and
    got a PARTIAL verdict; this v2 implements the actual methodology
    from the paper text and trade appendix.
  - What the paper does (from the full text):
    Universe: ~30 sector AND subsector ETFs (iShares + SPDR), selected
      on daily volume, years in existence, overlap, AUM, liquidity.
      From the trade appendix (816 trades, 2013-01-10 to 2023-08-30):
      IAI IAK IAT IBB IEO IEZ IGM IGN IGV IHE IHF IHI ITA ITB IYC IYG
      IYJ IYT IYZ SOXX XLB XLC XLE XLF XLI XLK XLP XLRE XLU XLV XLY.
    Selection: "equally invests in the top 5 ETFs that cross into the
      'improving quadrant' of a relative rotation graph" (RRG vs S&P
      500). Improving quadrant = RS-Ratio < 100 and RS-Momentum > 100
      (JdK methodology, via Optuma).
    Position sizing: equal weight (20% of equity per position, max 5).
    Risk management: Wilder Volatility Stop (WVS) — 5-day ATR x 2.5
      multiplier as a trailing stop per position. "A 5-day range is
      used since we are focused on weekly trends." Exit when close
      falls below the trailing stop.
    Absolute return strategy: comparison index is BIL (1-3m T-bills).
      "Can move to 100% cash when appropriate."
    Costs: "Results are provided by Optuma and Onpointe Risk Analyzer
      and assume a maximum 2% annual management fee." Trade appendix:
      "Does not include dividends, fees, or interest."
  - Paper's published results (PORTFOLIO STATISTICS, p.26):
    Total Return 424.10%; CAGR 16.80%; MaxDD -9.07%; Calmar 1.85;
    StdDev 10.43%; Sharpe 1.39; Beta 0.52; Mean monthly 1.35%.
    Period: trade appendix runs 2013-01-10 to 2023-08-30 (~10.6y;
    5.241x total return over 10.64y = 16.85% gross, vs 16.80%
    published net of 2% fee — consistent).
  - What we implemented (v2):
    * Universe: 29 ETFs (all from paper's trade list except IGN,
      which is delisted with no Yahoo history; labeled D1).
    * RRG: weekly JdK RS-Ratio / RS-Momentum vs SPY (W-FRI bars,
      14-week z-score normalization, x10 scale, labeled D2 — Optuma's
      exact smoothing unknown). Weekly signals execute the next
      trading day. (Corrected 2026-10-22: an earlier draft of this
      bullet said "daily / 14-day"; the code has always run weekly.)
    * Signal: ETF "crosses into" improving quadrant (RS-Ratio < 100
      and RS-Mom > 100 this week, not in improving last week), plus a
      distance-from-center filter (D7) and a post-stop cooldown (D8).
      Up to 5 positions; new signals ranked by RS-Momentum strength.
    * Sizing: 20% of equity per new position (matches trade appendix).
    * WVS: Wilder's ATR(5) x 2.5 trailing stop (highest close since
      entry minus 2.5*ATR). Exit on close < stop.
    * Weekly signals, daily stop monitoring (not month-end — the
      paper is a continuous strategy; labeled D3 vs our month-end
      convention).
    * No fees in our run (paper's 2% fee noted; our numbers are gross).
    * ATR: real OHLC True Range where the data/rothe/ohlc cache
      exists (17 iShares tickers); a close-based True Range proxy
      (2x |close - prev close|) for the remaining tickers, which have
      closes only in taa_prices.csv (labeled D6).
  - Our deviations / choices:
    (a) D1: IGN excluded (delisted, no data). 29/30 ETFs.
    (b) D2: JdK RS-Ratio/Momentum via 14-day z-score; Optuma's exact
        normalization/smoothing is proprietary.
    (c) D3: Weekly RRG signals with daily stop evaluation (paper is
        continuous; "focused on weekly trends", p.24).
    (d) D4: New signals when 5 positions held are skipped (paper does
        not specify replacement logic).
    (e) D5: No 2% management fee in our backtest (paper's results are
        net of 2%; ours are gross).
    (f) D6: True Range from real OHLC for the 17 iShares tickers with
        a data/rothe/ohlc cache; proxied from closes (2x |close - prev
        close|) for the other 13 tickers (SPDRs + IYT/IYZ).
    (g) D7: Distance filter — a cross counts only if the RRG distance
        from center sqrt(z_RS^2 + z_Mom^2) > 1.5 (z-units; = 15 points
        in this build's x10 scaling). The paper's final strategy text
        (p.24) states no distance filter; its Test 2 (p.14) explores
        distance > 2 (Optuma points). This build's 1.5 is a labeled
        reconstruction choice, NOT the paper's Test-2 threshold.
    (h) D8: 21-calendar-day cooldown before re-buying a ticker after
        a stop-out. The paper does not specify re-entry timing.
  - OUR RESULT v2 (2026-10-18):
    Full 2000-2026: 7.24% / 0.45 / -61.18% (452 trades).
    Paper period 2013-01-10 to 2023-08-30: 12.74% / 0.70 / -31.91%
      (149 trades, vs paper's 816).
    Paper: 16.80% / 1.39 / -9.07%.
    Verdict: METHODOLOGY VALIDATED, NUMBERS PARTIAL. v2 implements the
    paper's actual methodology (30-ETF universe, top-5 RRG improving
    crosses, 20% equal weight, 5-day x2.5 Wilder Volatility Stop) —
    fundamentally different from v1's abstract-based guess (9 sectors,
    top-3, inverse-vol, 12% vol-target overlay, no stops). The
    direction is correct (stops cut MaxDD from v1's -74% to -32% on
    the paper's period), but we cannot match the paper's -9.07% MaxDD /
    1.39 Sharpe without Optuma's proprietary RRG normalization and
    exact WVS logic. Trade frequency is 5x lower than paper's,
    suggesting our RRG signals are more selective (or Optuma's differ).
  - RECALIBRATION AUDIT (2026-10-22, existing caches only):
    * Baseline reproduced EXACTLY under the docstring's fresh-start
      convention (run from 2013-01-01, equity from 2013-05-21 after
      the 100-day warmup skip, to 2023-08-30): 12.74% / 0.70 / -31.91%,
      149 trades. (Slicing the full 2000-start run instead gives
      14.39-14.81% — pre-2013 positions carry in; not the docstring
      convention.) Full-history run also reproduces: 7.23% / 0.45 /
      -61.18%, 454 trades (docstring: 7.24% / 452).
    * Fee (class a/c, NOT the gap): paper stats are net of the 2%
      wrap fee (p.24; Portfolio Statistics p.26 lists Wrap Fee 2%;
      the trade appendix p.27 is gross — "Does not include dividends,
      fees, or interest"). Ours are gross per D5, code and docstring
      agree. Applying a 2%/yr fee to our fresh-start run gives
      10.41% / 0.59 / -32.05% — the fee convention WIDENS the gap, so
      it cannot explain our underperformance.
    * WVS (no contradiction found): PDF p.20 gives the standard TR
      definition (our OHLC path matches it), p.21 "multiplying the
      ATR by a factor", p.22 test criteria "5-day, 2.5 multiplier",
      p.24 "5-day range ... focused on weekly trends". Code uses
      ATR(5) x 2.5 with Wilder EWM smoothing (alpha=1/5) — matches.
      The PDF never states a trailing-stop formula (highest-close
      vs entry-anchored), so our highest-close trailing form is an
      unverifiable reconstruction choice, not a proven misread.
    * RRG cross (no contradiction found): improving = RS-Ratio < 100
      and RS-Momentum > 100, cross = in this week / not last week,
      top-5, ranked by RS-Momentum, executed next trading day — all
      consistent with pp.13-14, 24. Two undocumented code filters
      (D7 distance > 1.5, D8 21-day cooldown) were found and are now
      labeled above; both HELP and are not gap causes — removing
      them degrades the fresh-start run (dist=0: 10.48% / 0.62 /
      -34.53%, 207 trades; dist=0.2, the Test-2 >2-point equivalent
      in our scaling: 10.08% / 0.60 / -34.53%; cooldown=0: 8.99% /
      0.52 / -34.37%). They were kept; retuning them would be
      parameter mining.
    * Final classification: (e) structural / honest gap — the
      residual is Optuma's proprietary RRG normalization/smoothing
      (D2) and the PDF's unspecified WVS trailing formula; trade
      count 149 vs the paper's 816 follows from those, not from any
      fixable (a)-(d) defect. No logic change was made.

ALGORITHM INTUITION:
  Buy sectors that are turning up (entering the RRG "improving"
  quadrant = weak relative strength but positive momentum = early
  turn), hold them with a volatility-based trailing stop that gives
  winners room but cuts losers quickly. The stop, not the selection,
  is what keeps drawdowns shallow.

WHEN IT WORKS:
  In sector-rotation regimes where leadership turns gradually (the
  improving quadrant catches early turns). The trailing stop lets
  winners run (max hold in paper: 3.6 years).

WHEN IT DOESN'T:
  In violent whipsaws where stops trigger repeatedly (39 of 398
  round-trips in the paper held <= 7 days). High turnover + 2% fee
  drag in choppy markets.

PAPER-UNIQUE ITEMS:
  - RRG "improving quadrant" entry (not plain momentum).
  - Wilder Volatility Stop (5-day ATR x 2.5) as the risk control —
    this is the paper's key differentiator vs plain sector momentum.
  - Broad sector+subsector ETF universe (30 ETFs, not 9 sectors).
  - Absolute-return framing (vs BIL, can go 100% cash).

DRAWDOWN ANATOMY:
  Paper's MaxDD is -9.07% (vs our v1's -73.92% without stops). The
  WVS is the drawdown control: in 2008-style events the stops
  trigger across positions and the portfolio moves toward cash.
  (Observed in paper's stats; our v2 replication to confirm.)

WHERE TO FIND RESULTS:
  - Paper map row: data/paper_algorithm_map.csv (rothe entry).
  - v1 (abstract): research/sandbox/sandbox_strategy_rothe.py
  - v2 (full paper): this file.
  - Paper PDF: docs/literature/rothe_dynamic_sector_rotation_2023.pdf
  - Trade appendix: PDF pp.27-46 (816 trades).

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs. The JdK
  RRG normalization (D2) is an approximation — if Optuma's exact
  formula is obtained, update. Mark "needs review" over wrong.
"""

import os
import sys

import numpy as np
import pandas as pd

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, REPO_ROOT)
from algo import Algo  # noqa: E402

# Universe from the paper's trade appendix (p.27-46). IGN excluded (D1).
UNIVERSE = [
    "IAI",
    "IAK",
    "IAT",
    "IBB",
    "IEO",
    "IEZ",
    "IGM",
    "IGV",
    "IHE",
    "IHF",
    "IHI",
    "ITA",
    "ITB",
    "IYC",
    "IYG",
    "IYJ",
    "IYT",
    "IYZ",
    "SOXX",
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
]
BENCHMARK = "SPY"  # RRG benchmark (S&P 500)
CASH = "BIL"  # Absolute-return comparison

# Strategy parameters from the paper
RRG_LOOKBACK = 14  # JdK normalization window (D2)
WVS_ATR_PERIOD = 5  # "5-day range... focused on weekly trends"
WVS_MULT = 2.5  # "2.5 multiplier"
MAX_POSITIONS = 5  # "top 5 ETFs"
POSITION_PCT = 0.20  # Equal weight 20%


def _load_universe():
    """Load daily closes for the universe + SPY from taa_prices.csv
    and the downloaded iShares subsector cache. Also loads OHLC for
    ATR computation where available."""
    # Base: taa_prices.csv (has SPDR sectors + SPY + BIL + IYT/IYZ)
    base_cols = [
        "Date",
        BENCHMARK,
        CASH,
        "IYT",
        "IYZ",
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
    ]
    px = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=lambda c: c in base_cols, parse_dates=["Date"]
    )
    px = px.set_index("Date").sort_index()
    px = px[~px.index.duplicated(keep="first")]
    # Downloaded iShares subsectors (closes)
    sub_path = os.path.join(REPO_ROOT, "data", "rothe", "rothe_universe_prices.csv")
    if os.path.exists(sub_path):
        sub = pd.read_csv(sub_path, parse_dates=["Date"], index_col="Date")
        sub = sub[~sub.index.duplicated(keep="first")].sort_index()
        px.index = pd.to_datetime(px.index).tz_localize(None)
        sub.index = pd.to_datetime(sub.index).tz_localize(None)
        px = px.join(sub, how="outer")
    px = px.replace(0, np.nan)
    px = px[px.index.dayofweek < 5]

    # OHLC for ATR (downloaded iShares ETFs)
    ohlc = {}
    ohlc_dir = os.path.join(REPO_ROOT, "data", "rothe", "ohlc")
    if os.path.isdir(ohlc_dir):
        for fn in os.listdir(ohlc_dir):
            if fn.endswith(".csv"):
                t = fn[:-4]
                df = pd.read_csv(os.path.join(ohlc_dir, fn), parse_dates=["Date"], index_col="Date")
                df.index = pd.to_datetime(df.index).tz_localize(None)
                ohlc[t] = df[["High", "Low", "Close"]]
    return px, ohlc


def _jdk_rrg(px: pd.DataFrame, benchmark: str, lookback: int = 14):
    """Julius de Kempenaer Relative Rotation Graph components.

    RS-Ratio: z-score of (price / benchmark) normalized to 100.
    RS-Momentum: z-score of the daily change in RS-Ratio, normalized
      to 100. (D2: Optuma's exact smoothing is proprietary.)
    Returns DataFrames of rs_ratio and rs_mom (same shape as px).
    """
    ratio = px.div(px[benchmark], axis=0)
    mu = ratio.rolling(lookback, min_periods=lookback).mean()
    sd = ratio.rolling(lookback, min_periods=lookback).std()
    rs_ratio = 100.0 + (ratio - mu) / sd.replace(0, np.nan)

    roc = rs_ratio.diff()
    mu_m = roc.rolling(lookback, min_periods=lookback).mean()
    sd_m = roc.rolling(lookback, min_periods=lookback).std()
    rs_mom = 100.0 + (roc - mu_m) / sd_m.replace(0, np.nan)
    return rs_ratio, rs_mom


def _wilder_atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 5):
    """Wilder's smoothed ATR."""
    prev_close = close.shift(1)
    tr = pd.concat(
        [
            high - low,
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    # Wilder's smoothing: ATR = ((prior ATR * (n-1)) + TR) / n
    atr = tr.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    return atr


def _jdk_rrg_weekly(px: pd.DataFrame, benchmark: str, lookback: int = 14, scale: float = 10.0):
    """JdK RRG on weekly bars. Returns (rs_ratio, rs_mom, z_rs, z_mom)
    indexed by week."""
    pw = px.resample("W-FRI").last()
    ratio = pw.div(pw[benchmark], axis=0)
    mu = ratio.rolling(lookback, min_periods=lookback).mean()
    sd = ratio.rolling(lookback, min_periods=lookback).std()
    z_rs = (ratio - mu) / sd.replace(0, np.nan)
    rs_ratio = 100.0 + z_rs * scale
    roc = rs_ratio.diff()
    mu_m = roc.rolling(lookback, min_periods=lookback).mean()
    sd_m = roc.rolling(lookback, min_periods=lookback).std()
    z_mom = (roc - mu_m) / sd_m.replace(0, np.nan)
    rs_mom = 100.0 + z_mom * scale
    return rs_ratio, rs_mom, z_rs, z_mom


def _true_range(high: pd.Series, low: pd.Series, close: pd.Series):
    prev_close = close.shift(1)
    return pd.concat(
        [
            high - low,
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)


def run_backtest(
    px: pd.DataFrame,
    ohlc: dict = None,
    universe=None,
    benchmark=BENCHMARK,
    rrg_lookback=RRG_LOOKBACK,
    wvs_period=WVS_ATR_PERIOD,
    wvs_mult=WVS_MULT,
    max_positions=MAX_POSITIONS,
    position_pct=POSITION_PCT,
    dist_thresh=1.5,
    start="2000-01-01",
):
    """Rothe (2023) dynamic sector rotation.

    Weekly RRG signals; daily Wilder Volatility Stop management.
    Returns (equity, daily_returns, trades_list).
    """
    if ohlc is None:
        ohlc = {}
    if universe is None:
        universe = [t for t in UNIVERSE if t in px.columns]
    universe = [t for t in universe if t in px.columns and t != benchmark]
    closes = px[universe + [benchmark]].ffill()

    # Weekly RRG
    rs_ratio_w, rs_mom_w, z_rs_w, z_mom_w = _jdk_rrg_weekly(closes, benchmark, rrg_lookback)
    improving_w = (rs_ratio_w[universe] < 100.0) & (rs_mom_w[universe] > 100.0)
    dist_w = np.sqrt(z_rs_w[universe] ** 2 + z_mom_w[universe] ** 2)
    # Cross into improving with distance filter (Test 2)
    cross_w = improving_w & (~improving_w.shift(1).fillna(False).infer_objects(copy=False)) & (dist_w > dist_thresh)

    # Map weekly signals to daily: signal active on the week it appears
    # (use Friday close for the week; trade on next Monday open -> proxy
    # with next available daily close, T+1)
    daily_idx = closes.index
    # For each week, get the signal date (Friday) -> trade date (next Mon)
    sig_dates = {}
    for wdate in cross_w.index:
        row = cross_w.loc[wdate]
        sigs = [t for t in universe if row.get(t, False)]
        if sigs:
            # Rank by RS-Momentum
            sigs.sort(key=lambda t: -(rs_mom_w.loc[wdate, t] - 100.0))
            sig_dates[wdate] = sigs

    # Daily ATR (Wilder) for WVS
    atr = {}
    for t in universe:
        if t in ohlc:
            h, l, c = ohlc[t]["High"], ohlc[t]["Low"], ohlc[t]["Close"]
            # Align to closes index
            h = h.reindex(daily_idx).ffill()
            l = l.reindex(daily_idx).ffill()
            c = c.reindex(daily_idx).ffill()
            tr = _true_range(h, l, c)
        else:
            # Close-proxy TR (D6)
            c = closes[t]
            tr = (c - c.shift(1)).abs() * 2.0
        a = tr.ewm(alpha=1.0 / wvs_period, min_periods=wvs_period, adjust=False).mean()
        atr[t] = a
    atr = pd.DataFrame(atr, index=daily_idx)

    # Daily backtest
    idx = daily_idx[daily_idx >= pd.Timestamp(start)]
    warmup = 100  # enough for weekly RRG + ATR
    idx = idx[warmup:]

    positions = {}  # ticker -> {stop, shares, entry_px, entry_date}
    highest_since_entry = {}
    holdings = {}  # ticker -> shares
    last_sell_date = {}  # ticker -> date (cooldown to prevent immediate re-buy)
    COOLDOWN_DAYS = 21
    cash = 1.0
    equity_curve = []
    ret_curve = []
    trades = []
    prev_equity = 1.0

    # Precompute trade dates from weekly signals
    # For each Friday signal, trade on next trading day
    trade_signals = {}  # date -> [tickers]
    for wdate, sigs in sig_dates.items():
        # Next trading day after Friday
        pos = daily_idx.searchsorted(wdate, side="right")
        if pos < len(daily_idx):
            tdate = daily_idx[pos]
            trade_signals.setdefault(tdate, []).extend(sigs)

    for day in idx:
        today_px = closes.loc[day]
        # 1) Update stops and check exits
        for t in list(positions.keys()):
            c = today_px.get(t, np.nan)
            if pd.isna(c):
                continue
            h = highest_since_entry.get(t, c)
            h = max(h, c)
            highest_since_entry[t] = h
            a = atr.loc[day, t]
            if pd.isna(a) or a <= 0:
                continue
            new_stop = h - wvs_mult * a
            old_stop = positions[t]["stop"]
            stop = max(old_stop, new_stop) if old_stop else new_stop
            positions[t]["stop"] = stop
            if c < stop:
                shares = positions[t]["shares"]
                proceeds = shares * c
                cash += proceeds
                trades.append((t, "Sell", day, c, shares))
                del positions[t]
                del holdings[t]
                del highest_since_entry[t]
                last_sell_date[t] = day
        # 2) New entries from weekly signals
        if day in trade_signals and len(positions) < max_positions:
            sigs = [
                t
                for t in trade_signals[day]
                if t not in positions
                and not pd.isna(today_px.get(t))
                # Cooldown: don't re-buy immediately after stop-out
                and (t not in last_sell_date or (day - last_sell_date[t]).days >= COOLDOWN_DAYS)
            ]
            # Already ranked by RS-Mom; take top slots
            slots = max_positions - len(positions)
            for t in sigs[:slots]:
                c = today_px[t]
                a = atr.loc[day, t]
                if pd.isna(a) or a <= 0:
                    continue
                entry_stop = c - wvs_mult * a
                alloc = min(prev_equity * position_pct, cash)
                if alloc <= 0:
                    continue
                shares = alloc / c
                cash -= alloc
                holdings[t] = shares
                positions[t] = {"entry_px": c, "stop": entry_stop, "shares": shares, "entry_date": day}
                highest_since_entry[t] = c
                trades.append((t, "Buy", day, c, shares))
        # 3) Mark to market
        mkt = sum(holdings[t] * today_px.get(t, 0.0) for t in holdings if not pd.isna(today_px.get(t, np.nan)))
        equity = cash + mkt
        equity_curve.append(equity)
        ret_curve.append(equity / prev_equity - 1.0 if prev_equity else 0.0)
        prev_equity = equity

    eq = pd.Series(equity_curve, index=idx)
    rt = pd.Series(ret_curve, index=idx)
    return eq, rt, trades


ROTHE2_MODE_REGISTRY = {
    "rothe2_rrg_wvs": {
        "label": "Rothe (2023) full-paper: top-5 RRG improving-quadrant "
        "crosses, 20% equal weight, 5-day x2.5 Wilder Vol Stop",
        "kind": "rrg_wvs",
        "tickers": {"universe": UNIVERSE},
        "citation": "Rothe (2023) Dynamic Sector Rotation, SSRN 4573209: "
        "16.80% CAGR / -9.07% MaxDD / 1.39 Sharpe (2013-2023, "
        "net of 2% fee).",
    },
}

MODE_REGISTRY = ROTHE2_MODE_REGISTRY


class Rothe2(Algo):
    """Rothe (2023) dynamic sector rotation — full-paper implementation."""

    def __init__(self, kind: str = "rrg_wvs", mode: str = "rothe2_rrg_wvs", **kwargs):
        super().__init__(min_history_days=300, **kwargs)
        self.kind = kind
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Rothe2":
        key = mode if mode in ROTHE2_MODE_REGISTRY else mode.lower()
        if key not in ROTHE2_MODE_REGISTRY:
            raise ValueError(f"Unknown rothe2 mode: {mode}")
        kwargs.pop("mode", None)
        return Rothe2(kind=ROTHE2_MODE_REGISTRY[key]["kind"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None):
        px, ohlc = _load_universe()
        equity, port, trades = run_backtest(px, ohlc=ohlc)
        return {"equity": equity, "returns": port, "trades": trades}


__all__ = ["Rothe2", "ROTHE2_MODE_REGISTRY", "MODE_REGISTRY"]


def _stats(equity: pd.Series):
    r = equity.pct_change().dropna()
    yrs = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = float(equity.iloc[-1] ** (1 / yrs) - 1)
    sharpe = float(r.mean() / r.std() * np.sqrt(252)) if r.std() else np.nan
    dd = float((equity / equity.cummax() - 1).min())
    return cagr, sharpe, dd


if __name__ == "__main__":
    algo = Rothe2.from_registry("rothe2_rrg_wvs")
    out = algo.run()
    c, s, d = _stats(out["equity"])
    print(f"rothe2_rrg_wvs: CAGR {c:7.2%}  Sharpe {s:5.2f}  MaxDD {d:7.2%}")
    print(f"Trades: {len(out['trades'])}")
    print(f"Period: {out['equity'].index[0].date()} to {out['equity'].index[-1].date()}")
    print("Paper: 16.80% / 1.39 / -9.07% (2013-01-10 to 2023-08-30, net of 2% fee)")
