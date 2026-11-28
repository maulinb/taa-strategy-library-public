#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Sherman & Marian McClellan (1989), "Patterns for Profit"
  - URL: n/a
  - Status: verified replication
  - What we implemented: 19d EMA - 39d EMA of daily net advances; <-70 oversold -> 100% SPY; >+100 -> 50/50.
  - Our deviations: S&P 500 net advances scaled x2.7 to NYSE issue scale (empirically calibrated so -70/+60 hit ~8th/92nd pct; first-principles 2000/500=4 overshoots). Survivorship bias: current constituents backfilled.
  - Validation: Ours 11.07%/0.57/-55.52% (2007-01→2026-10, 7.7 trades/yr) vs SPY B&H 10.77%/0.55/-55.19% same window; marginally beats B&H, no crash protection
  - 2026-10-13 audit fix: removed the in-code B.shift(1); B_d[t] now carries
    the signal decided at close t (Convention A) and the runner's B.shift(1)
    applies the one-day execution lag. Previously double-shifted (two-day
    stale signal). Quoted figures pre-date the fix; re-validate on the next
    full run.

MARKET BREADTH TOOLKIT — McClellan, % above 50d MA, A/D line, new highs/lows.
---------------------------------------------------------------------------
Four classic breadth indicators computed from S&P 500 constituent daily
prices, used as short-term tactical signals on SPY/BIL.

INDICATORS:
  1. McClellan Oscillator = 19d EMA(net advances) - 39d EMA(net advances),
     where net advances = advances - declines each day. McClellan's own
     thresholds: < -70 = oversold (buy), > +60 = overbought (caution).
     [McClellan & McClellan, "Patterns for Profit" (1989)]
  2. % of S&P 500 stocks above their 50-day MA. Practitioner convention:
     < 20% = washed out (buy), > 80% = extended (caution).
  3. Advance/Decline line = cumulative net advances. Bullish divergence:
     A/D at 63d high while SPY is not (internal strength). Bearish:
     A/D at 63d low while SPY is not.
  4. New highs/new lows: % of stocks at 252d high minus % at 252d low.
     Hindenburg Omen: new highs > 2.2% AND new lows > 2.2% on the same
     day = warning. [Hindenburg Omen, Miekka (2010)]

MODES:
  breadth_mcclellan:  McClellan < -70 -> 100% SPY; > +100 -> 50/50;
                      else 100% SPY.
  breadth_pct_above:  %above50d < 20% -> 100% SPY; > 80% -> 50/50;
                      else 100% SPY.
  breadth_composite:  vote of the 4 indicators (+1 bullish / -1 bearish /
                      0 neutral). Sum >= +3 -> 100% SPY; <= -3 -> 100% BIL;
                      else 70/30 SPY/BIL.

CITATIONS:
  - McClellan, S. & McClellan, T. (1989), "Patterns for Profit".
  - Hindenburg Omen: Miekka, J. (2010); 2.2% threshold on NYSE new
    highs AND new lows the same day.
  - % above 50d MA 20/80: practitioner convention (StockCharts).

ASSUMPTIONS (flagged):
  - A1: NYSE issue-count scale. McClellan's -70/+60 were calibrated on
    ~2000 NYSE issues as tail events. S&P 500 net advances are scaled x2.7
    (empirically calibrated so -70/+60 fall at ~8th/92nd percentiles,
    matching his intent). First-principles 2000/500=4 overshoots because
    S&P 500 breadth is more volatile per-issue than 1970s NYSE.
  - A2: SURVIVORSHIP BIAS. The panel uses the CURRENT S&P 500 constituent
    list (data/sp500_constituents.csv) applied backward. Stocks that were
    in the index but later dropped out (or went bankrupt) are missing;
    early history overstates breadth. All pre-~2010 breadth is biased
    toward survivors. Labeled, not corrected.
  - A3: advances/declines from constituent daily returns (>0 / <0);
    flat days and NaN excluded. Not true NYSE A/D (which includes all
    listed issues) — S&P 500 only.
  - A4: new highs/lows use 252-trading-day rolling max/min per ticker.
  - A5: composite vote thresholds (+3/-3 of 4 votes) are OUR SPEC. The
    NH/NL vote uses +5%/-2% (not symmetric 0) because net new highs/lows
    is structurally positive (median +3.9%); a 0 threshold would vote
    bullish 75% of days. Calibrated for roughly balanced tails.
  - A6: signals computed on daily closes; positions applied next trading
    day (shift(1)), no lookahead. Valid start = 260 trading days after
    panel start (252 for highs/lows + warmup).

ALGORITHM INTUITION:
  Bets that market internals (advancers vs decliners, new highs/lows, put/call ratios) reveal the health of a rally before price does. Narrow leadership or deteriorating breadth warns of fragile markets.

WHEN IT WORKS:
  Topping processes where breadth deteriorates for weeks before price breaks — late 2007, early 2020. Breadth thrusts (Zweig) reliably mark washout bottoms and strong re-entry points. Validated: Ours 8.32%/0.60/-41.25% (2007-01→2026-10, 0.1 trades/yr); +/-3 threshold too strict -> de facto 70/30; better Sharpe/DD than B&H but barely tactical

WHEN IT DOESN'T:
  Strong narrow rallies (mega-cap led, 2023-2024) where breadth looks 'bad' for months while price keeps rising — persistent false warnings. Sentiment is better at marking extremes than timing the middle.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Vote thresholds and NH/NL +5%/-2% OUR SPEC. Same survivorship bias. Replication status: assumed. Key parameters from source: 100%, 100%.

DRAWDOWN ANATOMY:
  - Episode: 2023-2024: persistent false warnings during mega-cap rally
    Cause: false signal (narrow leadership)
    Mechanism: Breadth deteriorated for months (few stocks leading) while price kept rising on mega-cap strength. Defensive signals based on breadth missed a 40%+ rally.
    Recovery: N/A — opportunity cost.
    Lesson: Breadth is a topping indicator with a highly variable lead time — it can warn 18 months early. Don't act on breadth alone; require price confirmation.
    [observed 2023-2024]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific:
      data/sp500_prices.parquet (S&P 500 constituent prices)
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

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_prices.parquet"],
    "csv": ["sp500_constituents.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
PANEL_CACHE = os.path.join(HERE, "data", "sp500_prices.parquet")
CONSTITUENTS = ensure_cache("sp500_constituents.csv")

# --- published / practitioner parameters ---
MCC_FAST, MCC_SLOW = 19, 39
MCC_OVERSOLD, MCC_OVERBOUGHT = -70.0, 60.0  # McClellan's own thresholds
MCC_SCALE = 2.7  # A1: calibrated so McClellan's
# -70/+60 fall at ~8th/92nd pct
# (his intent: tail events).
# First-principles 2000/500=4
# overshoots: S&P 500 breadth is
# more volatile per-issue than
# 1970s NYSE (higher large-cap
# correlation).
PCT_MA_WINDOW = 50
PCT_WASHED_OUT, PCT_EXTENDED = 20.0, 80.0  # practitioner convention
AD_DIVERGENCE_WINDOW = 63
NH_NL_WINDOW = 252
HINDENBURG_PCT = 2.2  # % of issues (Miekka)

WARMUP_DAYS = 260


# ============================================================
# CONSTITUENT PANEL
# ============================================================
def load_constituent_panel():
    """Return (panel, source_label): daily closes, columns = tickers."""
    if os.path.exists(PANEL_CACHE):
        px = pd.read_parquet(PANEL_CACHE)
        return px.sort_index(), f"data/sp500_prices.parquet ({px.shape[1]} tickers)"

    # fallback: download current constituents via yfinance
    c = pd.read_csv(CONSTITUENTS)
    syms = [s.replace(".", "-") for s in c["Symbol"].tolist()]
    frames = {}
    B = 100
    for i in range(0, len(syms), B):
        batch = syms[i : i + B]
        d = yf.download(batch, start="1995-01-01", auto_adjust=True, progress=False, threads=True)
        cl = d["Close"] if isinstance(d.columns, pd.MultiIndex) else d.to_frame()
        frames[i] = cl
    px = pd.concat(frames.values(), axis=1)
    px = px.loc[:, ~px.columns.duplicated()]
    inv = {s.replace(".", "-"): s for s in c["Symbol"].tolist()}
    px.columns = [inv.get(s, s) for s in px.columns]
    px.to_parquet(PANEL_CACHE)
    return px.sort_index(), "yfinance download (cached to parquet)"


# ============================================================
# BREADTH INDICATORS
# ============================================================
def compute_breadth(panel: pd.DataFrame) -> pd.DataFrame:
    """Daily breadth indicators from constituent close panel."""
    ret = panel.pct_change(fill_method=None)
    adv = (ret > 0).sum(axis=1)
    decl = (ret < 0).sum(axis=1)
    n_valid = ret.notna().sum(axis=1).replace(0, np.nan)
    net = adv - decl

    # 1. McClellan Oscillator (scaled to NYSE issue-count scale, A1)
    mcc_raw = net.ewm(span=MCC_FAST, adjust=False).mean() - net.ewm(span=MCC_SLOW, adjust=False).mean()
    mcclellan = mcc_raw * MCC_SCALE

    # 2. % above 50-day MA
    ma50 = panel.rolling(PCT_MA_WINDOW, min_periods=PCT_MA_WINDOW).mean()
    above = panel > ma50
    pct_above = 100.0 * above.sum(axis=1) / n_valid

    # 3. A/D line + divergences
    ad_line = net.cumsum()
    ad_hi = ad_line == ad_line.rolling(AD_DIVERGENCE_WINDOW, min_periods=AD_DIVERGENCE_WINDOW).max()

    # 4. new highs / new lows
    roll_max = panel.rolling(NH_NL_WINDOW, min_periods=NH_NL_WINDOW).max()
    roll_min = panel.rolling(NH_NL_WINDOW, min_periods=NH_NL_WINDOW).min()
    nh = panel >= roll_max
    nl = panel <= roll_min
    pct_nh = 100.0 * nh.sum(axis=1) / n_valid
    pct_nl = 100.0 * nl.sum(axis=1) / n_valid
    net_nhnl = pct_nh - pct_nl
    hindenburg = (pct_nh > HINDENBURG_PCT) & (pct_nl > HINDENBURG_PCT)

    out = pd.DataFrame(
        {
            "adv": adv,
            "decl": decl,
            "n_valid": n_valid,
            "mcclellan": mcclellan,
            "pct_above50": pct_above,
            "ad_line": ad_line,
            "ad_63d_high": ad_hi,
            "pct_new_high": pct_nh,
            "pct_new_low": pct_nl,
            "net_nhnl": net_nhnl,
            "hindenburg": hindenburg,
        },
        index=panel.index,
    )
    return out


# ============================================================
# MODE REGISTRY
# ============================================================
# Per-algorithm ticker roles — the single place to update tickers for Breadth.
# Each registry entry references this via "tickers". Algo logic reads tickers
# from self.config["tickers"], never from literals.
_TICKERS = {
    "equity": "SPY",  # equity leg
    "cash": "BIL",  # cash leg
}

BREADTH_MODE_REGISTRY = {
    "breadth_mcclellan": {
        "tickers": _TICKERS,
        "label": "McClellan Oscillator tactical (oversold buy / extended trim)",
        "funds": ["SPY", "BIL"],
        "citation": (
            "McClellan & McClellan (1989): osc = 19dEMA-39dEMA of net "
            "advances; <-70 oversold, >+60 overbought. S&P500 net scaled "
            "x4 to NYSE issue scale (A1). Survivorship bias labeled (A2)."
        ),
    },
    "breadth_pct_above": {
        "tickers": _TICKERS,
        "label": "% of S&P 500 above 50d MA tactical",
        "funds": ["SPY", "BIL"],
        "citation": (
            "Practitioner convention (StockCharts): <20% washed out -> buy, "
            ">80% extended -> trim. Survivorship bias labeled (A2)."
        ),
    },
    "breadth_composite": {
        "tickers": _TICKERS,
        "label": "Breadth composite vote (McClellan + %above + A/D + NH/NL)",
        "funds": ["SPY", "BIL"],
        "citation": (
            "4-vote composite; vote thresholds OUR SPEC (A5). Components: "
            "McClellan (1989), %above50d (practitioner), A/D divergence "
            "(OUR SPEC), Hindenburg 2.2% (Miekka 2010). Survivorship "
            "bias labeled (A2)."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"BreadthTactical": ["breadth_mcclellan", "breadth_pct_above", "breadth_composite"]}


# ============================================================
# STRATEGY
# ============================================================
class BreadthTactical(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "BreadthTactical":
        key = mode.lower()
        if key not in BREADTH_MODE_REGISTRY:
            raise ValueError(f"Unknown breadth registry mode: {mode}")
        cfg = BREADTH_MODE_REGISTRY[key].copy()
        return BreadthTactical(
            funds=kwargs.pop("funds", cfg["funds"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(self, funds, mode="breadth_mcclellan", config=None, **kwargs):
        super().__init__(min_history_days=WARMUP_DAYS, **kwargs)
        self.config = config if config is not None else {}
        self.funds = list(funds)
        self.mode = mode
        self.investable = sorted(set(self.funds))
        self._panel_source = None
        self._breadth = None

    def _signals(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        """Daily signal frame aligned to prices_daily index (no lookahead:
        caller shifts weights by 1)."""
        px = prices_daily[self.funds].sort_index()
        panel, source = load_constituent_panel()
        self._panel_source = source

        br = compute_breadth(panel)
        self._breadth = br
        # align indicators to the strategy price index (ffill = last known)
        br = br.reindex(px.index).ffill()

        spy = px[self.config["tickers"]["equity"]]
        spy_63d_high = spy == spy.rolling(AD_DIVERGENCE_WINDOW, min_periods=AD_DIVERGENCE_WINDOW).max()
        spy_63d_low = spy == spy.rolling(AD_DIVERGENCE_WINDOW, min_periods=AD_DIVERGENCE_WINDOW).min()

        sig = pd.DataFrame(index=px.index)
        sig["mcclellan"] = br["mcclellan"]
        sig["pct_above50"] = br["pct_above50"]
        # A/D divergence votes
        sig["ad_bull_div"] = br["ad_63d_high"] & (~spy_63d_high)
        sig["ad_bear_div"] = (
            br["ad_line"] == br["ad_line"].rolling(AD_DIVERGENCE_WINDOW, min_periods=AD_DIVERGENCE_WINDOW).min()
        ) & (~spy_63d_low)
        sig["hindenburg"] = br["hindenburg"].fillna(False)
        sig["net_nhnl"] = br["net_nhnl"]
        return sig

    def _compute_daily_weights(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        sig = self._signals(prices_daily)
        B = pd.DataFrame(0.0, index=sig.index, columns=self.investable)

        if self.mode == "breadth_mcclellan":
            spy_w = pd.Series(1.0, index=sig.index)
            spy_w[sig["mcclellan"] > 100.0] = 0.5  # extended: trim
            # oversold (< -70) and default: full SPY
            B[self.config["tickers"]["equity"]] = spy_w
            B[self.config["tickers"]["cash"]] = 1.0 - spy_w

        elif self.mode == "breadth_pct_above":
            spy_w = pd.Series(1.0, index=sig.index)
            spy_w[sig["pct_above50"] > PCT_EXTENDED] = 0.5
            B[self.config["tickers"]["equity"]] = spy_w
            B[self.config["tickers"]["cash"]] = 1.0 - spy_w

        elif self.mode == "breadth_composite":
            v_mcc = pd.Series(0, index=sig.index)
            v_mcc[sig["mcclellan"] < MCC_OVERSOLD] = 1
            v_mcc[sig["mcclellan"] > MCC_OVERBOUGHT] = -1
            v_pct = pd.Series(0, index=sig.index)
            v_pct[sig["pct_above50"] < PCT_WASHED_OUT] = 1
            v_pct[sig["pct_above50"] > PCT_EXTENDED] = -1
            v_ad = pd.Series(0, index=sig.index)
            v_ad[sig["ad_bull_div"]] = 1
            v_ad[sig["ad_bear_div"]] = -1
            v_nh = pd.Series(0, index=sig.index)
            # net_nhnl is structurally positive (median +3.9% in a secular
            # bull market); symmetric thresholds would bias bullish. Use
            # +5%/-2% (OUR SPEC) for roughly balanced tails.
            v_nh[(sig["net_nhnl"] > 5.0) & (~sig["hindenburg"])] = 1
            v_nh[(sig["net_nhnl"] < -2.0) | (sig["hindenburg"])] = -1
            votes = v_mcc + v_pct + v_ad + v_nh

            spy_w = pd.Series(0.7, index=sig.index)
            spy_w[votes >= 3] = 1.0
            spy_w[votes <= -3] = 0.0
            B[self.config["tickers"]["equity"]] = spy_w
            B[self.config["tickers"]["cash"]] = 1.0 - spy_w
        else:
            raise ValueError(f"Unknown mode: {self.mode}")

        return B.fillna(0.0)

    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        px = prices_daily[self.funds].dropna()
        panel, _ = load_constituent_panel()
        start = panel.index[WARMUP_DAYS]
        start = max(start, px.index[0])
        return start

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        if prices_daily is None:
            B = self._compute_daily_weights(prices_daily)
            start = self.compute_valid_start_date(prices_daily)
        else:
            B = self._compute_daily_weights(prices_daily)
            start = self.compute_valid_start_date(prices_daily)
        px = prices_daily[self.investable].loc[start:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)
        B_d = B.reindex(px.index).fillna(0.0)
        # Convention A (fixed 2026-10-13): B_d[t] = weights decided at close t
        # (signals use data through t); the runner's B.shift(1) applies the
        # one-day execution lag. The old B.shift(1) here stacked with the
        # runner's shift into a two-day stale signal.
        zero = B_d.sum(axis=1) < 1e-12
        B_d.loc[zero, "BIL"] = 1.0
        B_d = B_d.reindex(columns=self.investable)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN
# ============================================================
def main():
    from data_loader import load_prices_with_fallback
    from utils_plotting import compute_stats

    prices = load_prices_with_fallback(["SPY", "BIL"])
    prices = prices[prices.index.dayofweek < 5]  # weekdays only

    for mode in BREADTH_MODE_REGISTRY:
        algo = BreadthTactical.from_registry(mode)
        print(f"\n>>> Running: {mode}")
        res = algo.run(prices)
        print(f"Panel source: {algo._panel_source}")

        # runner convention (Convention A): res.B[t] = weights decided at
        # close t; returns use one shift for the one-day execution lag
        # (matches run_all_strategies.py). Fixed 2026-10-13: run_daily_direct
        # no longer pre-shifts (old code double-shifted into a 2-day lag).
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        eq = (1 + rets).cumprod()
        s = compute_stats(eq)
        n_days = len(res.B)
        n_changes = int((res.B["SPY"].diff().abs() > 1e-9).sum())
        yrs = n_days / 252.0
        print(f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  MaxDD {s['MaxDD']:.2%}")
        print(f"  weight changes: {n_changes} over {yrs:.1f}y = {n_changes / max(yrs, 1e-9):.1f}/yr")

        # buy-hold comparison on the same window
        spy_eq = (1 + prices["SPY"].loc[res.B.index].pct_change().fillna(0)).cumprod()
        sb = compute_stats(spy_eq)
        print(f"  SPY B&H: CAGR {sb['CAGR']:.2%}  Sharpe {sb['Sharpe']:.2f}  MaxDD {sb['MaxDD']:.2%}")

        br = algo._breadth
        if br is not None:
            print(
                f"  McClellan range: [{br['mcclellan'].min():.0f}, "
                f"{br['mcclellan'].max():.0f}]  "
                f"days<-70: {(br['mcclellan'] < -70).sum()}  "
                f"days>+60: {(br['mcclellan'] > 60).sum()}"
            )
            print(f"  Hindenburg days: {int(br['hindenburg'].sum())}")


if __name__ == "__main__":
    main()
