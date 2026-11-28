#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MAX EFFECT WITH VIX LEVERAGE SCALING (MAXVIX) — QuantConnect Research
#20886 overlaying Bali, Cakici & Whitelaw (2011).

Monthly, long-only: hold the bottom-MAX(5) decile (the NON-lottery
names — lowest mean of the 5 largest daily returns over the trailing
21 trading days), capped at 25 stocks, equal-weight. Gross leverage
scales with the VIX: 1.5x at VIX <= 15, linear down to 1.0x at
VIX >= 30 (the QuantConnect overlay — NOT in the 2011 paper).

SOURCE:
  - Community implementation: QuantConnect Research #20886, "The MAX
    Effect with VIX-Based Leverage Scaling" (Derek Melchin;
    quantconnect.com/research/20886; page current Oct 2026, captured
    2026-10-22). FULL RULE + CODE published in the post; every rule
    below was verified line-by-line against the post on 2026-10-22:
      * Rebalance: monthly, first trading day, 08:00 ET (universe
        selection runs 07:00-08:00, so the rebalance sees that day's
        universe, built from data through the prior close).
      * Universe filters: has fundamentals, price > $5, market cap
        > $1bn, exclude REITs (is_reit) and depositary receipts
        (is_depositary_receipt); at rebalance require 21-day average
        dollar volume >= $5m.
      * Factor: MAX(5) = mean of the 5 largest daily returns over the
        trailing 21 trading days (daily returns on ADJUSTED price).
      * Portfolio: bottom-MAX decile, selection size =
        min(25, eligible // 10), equal-weight.
      * Leverage: L(VIX) = 1.5 if VIX <= 15; 1.5 - (VIX-15)/15 * 0.5
        for 15 < VIX < 30; 1.0 if VIX >= 30. Re-checked intra-month
        on VIX crossings of 15/30 with pro-rata rescaling of every
        position.
      * Robustness grid: top_returns 3-7 x portfolio size 15-35; all
        25 cells beat SPY Sharpe (range 0.474-0.585).
      * Claimed: Sharpe 0.57 (Jan 1998 - Jun 2026) vs SPY buy-and-hold
        Sharpe 0.335 over the same window. No CAGR / MaxDD headline
        published.
  - Underlying paper: Bali, Cakici & Whitelaw (2011), "Maxing out:
    Stocks as lotteries and the cross-section of expected returns",
    Journal of Financial Economics 99(2), 427-446. DOI
    10.1016/j.jfineco.2010.08.014. Sample Jul 1962 - Dec 2005, CRSP
    all-US stocks, MAX = maximum (single) daily return over the prior
    month: "Average raw and risk-adjusted return differences between
    stocks in the lowest and highest MAX deciles exceed 1% per month",
    robust to size / value / momentum / reversal / liquidity /
    skewness controls (RePEc abstract, captured 2026-10-22; full text
    paywalled — see docs/literature/DOWNLOAD_LOG.md). The paper has NO
    leverage overlay, NO 25-stock cap, NO $1bn/$5m filters: those are
    QuantConnect's implementation choices. The paper's headline is a
    long-short DECILE SPREAD; the QC strategy (and this build) is
    long-only, so the paper's >1%/mo spread is NOT the validation
    target — the QC Sharpe-vs-SPY claim is. The decile spread is
    reported as a diagnostic (see run_validation).
  - Replication status: LABELED RECONSTRUCTION of the QC rule on the
    repo's S&P 500 PIT stack. The QC rule itself is replicated
    exactly where the repo data allows; deviations A1-A6 below are
    data-driven, each labeled, none silent.
  - Deviations:
      A1 — MARKET-CAP FILTER PROXIED BY UNIVERSE (loud label): the
        repo caches carry NO point-in-time market cap / shares
        outstanding, so the $1bn filter cannot be applied name-by-name.
        It is proxied by S&P 500 PIT membership itself: index
        inclusion requires a market cap far above $1bn throughout
        2015-2026 (the S&P 500 minimum-cap guideline rose from ~$5bn
        to ~$14.5bn over the window), so membership is a STRICTER
        screen than the QC filter and the $1bn leg is non-binding by
        construction on this universe. The real universe deviation is
        the universe itself: QC trades the full liquid US universe
        (thousands of names, small caps included — where the paper
        says lottery demand concentrates); we trade ~500 large caps.
      A2 — REIT EXCLUSION VIA CURRENT-SNAPSHOT SECTOR PROXY: QC drops
        is_reit names from fundamentals. The repo has no PIT REIT flag;
        we exclude the 30 tickers whose CURRENT GICS sector (data/
        sp500_sectors.csv snapshot) is "Real Estate". Not PIT (a name
        that entered/exited REIT status mid-window is misclassified),
        and CBRE/CSGP-type services names in that sector are excluded
        though not REITs. Depositary-receipt exclusion NOT applied (no
        flag in caches; S&P 500 ADR count is a handful of names).
      A3 — WINDOW: QC claims Jan 1998 - Jun 2026. Our OHLCV panel
        (the only repo panel with BOTH prices and volume, needed for
        the $5m ADV filter) starts 2015-01-02, so signals run
        2015-02-27 -> 2026-10-09 (141 monthly signals, ~443 eligible
        names/month). This window is one long bull market with two
        sharp crashes — it contains NONE of the 1998-2014 stretch
        (dot-com bust, GFC) where a defensive low-MAX book plausibly
        earned the QC Sharpe gap. Window mismatch is first-order here
        and is stated in every comparison below.
      A4 — LEVERAGE FINANCING AT 0 (labeled assumption): the levered
        mode's gross weights sum to L in (1.0, 1.5]; the borrowed
        (L - 1) fraction is financed at 0% — the cash leg earns 0 and
        no margin interest is charged. This matches the QC code as
        published (it scales PortfolioTargets; no borrow-cost term is
        modeled in the research snippet) and the repo engine
        convention (AlgoResult charges (gross - 1) * rf_rate with
        rf_rate = 0). It is OPTIMISTIC for live trading: run_
        validation() reports a 300bp/yr borrow-cost sensitivity
        (levered CAGR 8.90% -> 7.68%, Sharpe 0.49 -> 0.42 on our
        window). If promoted, the runner's B/X encoding would need a
        synthetic financing leg (a negative-weight cash/borrow ticker
        in X whose returns carry the borrow rate) — NOT built here;
        sandbox standalone engine only, per the build spec.
      A5 — LEVERAGE RE-CHECKED DAILY, not only on 15/30 crossings:
        L(VIX) is continuous between the thresholds, so the QC
        crossing-triggered rescale and a daily recompute coincide at
        every crossing; they differ only by intra-zone drift (we
        track the current VIX level daily; QC holds the month-start
        leverage inside the zone until a boundary is crossed). Ours
        is the smoother, slightly more responsive variant; labeled,
        economically second-order.
      A6 — EXECUTION TIMING: QC rebalances 08:00 ET on the first
        trading day using data through the prior close. Ours: signal
        at month-end close T (MAX window ends T), weights earn from
        T+1 (AlgoResult Convention A: B[T] decided at close T, held
        over (T, T+1]). Same information set, same one-day lag; no
        lookahead. Prices are the repo's FMP EOD closes (sp500_ohlcv
        .parquet — the same panel sandbox_strategy_maxreversal.py
        uses); QC uses QuantConnect adjusted prices. Gross of
        transaction costs (QC headline is also gross as published).

ALGORITHM INTUITION:
  Some investors overpay for lottery-like payoffs: a stock that just
  printed a few spectacular up-days gets bid past fundamentals by
  skewness-seeking, poorly diversified buyers, and subsequently
  underperforms; the calm names nobody got excited about are left
  underpriced and win on a risk-adjusted basis (Bali et al. 2011).
  MAX(5) — the average of the month's five best daily returns — is a
  robust gauge of that lottery character (less noisy than the single
  maximum). The strategy harvests the premium from the long side only
  (buy the NON-lotteries), avoiding the crash/borrow risk of shorting
  the high-MAX leg. The VIX overlay is a separate, QuantConnect-added
  bet: the anomaly compounds steadiest in calm regimes, so lever the
  quiet times 1.5x and step back to 1.0x when implied vol says the
  tape is dangerous. Note what the long-only low-MAX book actually
  IS in a large-cap universe: a defensive, low-volatility portfolio
  (first signal's picks: MRK, GIS, PG, UPS, K, KMB...). Its fate is
  therefore tied to the low-vol factor as much as to lottery
  mispricing — which is exactly what our window shows (below).

WHEN IT WORKS:
  Broad, dispersed cross-sections with heavy retail lottery demand
  and no single runaway momentum theme: the paper's 1962-2005 CRSP
  sample (low-minus-high MAX decile spread > 1%/mo) and, per QC, the
  full 1998-2026 US universe (Sharpe 0.57 vs SPY 0.335, all 25 grid
  cells ahead). Defensive books also earn their keep across full
  cycles that INCLUDE bears: the low-MAX book's vol is structurally
  below the market's, so through a bust its Sharpe gap vs SPY widens
  even when raw returns lag.

WHEN IT DOESN'T:
  A single-theme bull market in large caps — OUR window. 2015-2026
  was dominated by exactly the high-MAX names the strategy avoids
  (volatile mega-cap growth / meme / AI winners compounding for a
  decade), while the low-MAX book sat in staples/healthcare/
  utilities defensives. Measured on S&P 500 PIT 2015-2026 the effect
  INVERTS: the top-MAX diagnostic book returned 19.61%/yr vs the
  low-MAX book's 7.24%/yr, and the low-minus-top monthly spread is
  -14.21%/yr (t = -1.98). Crash windows do not rescue it here: in
  the COVID crash the levered book drew down -36.52%, MORE than SPY
  (-34.10% same window), because 1.38x average leverage overwhelmed
  the defensive names' lower beta on the way down. The VIX overlay
  adds raw return (8.90% vs 7.24%) at proportionally more vol — it
  does not fix a wrong-signed cross-sectional bet for the regime.

PAPER-UNIQUE ITEMS:
  - MAX(5): mean of the FIVE largest daily returns in 21 trading
    days. Bali et al.'s original is MAX(1) (the single maximum); the
    5-return average is the QC/paper-tradition robustification (Bali
    et al. report MAX(5) variants in robustness). It is a measure of
    recent extreme UPSIDE only — not volatility, not drawdown.
  - The VIX leverage schedule is QC's, not the paper's: thresholds
    15/30, cap 1.5x, floor 1.0x (never delevers below 1x, never
    shorts vol spikes — it only ADDS leverage in calm times).
  - The 25-stock cap with selection size min(25, eligible // 10):
    on our ~443-name eligible cross-section the cap BINDS (decile
    would be ~44), so the book is the 25 calmest names, not the full
    bottom decile. The QC grid says size matters little (20 is the
    peak); on our window the cap makes the book MORE concentrated in
    ultra-defensives than a full decile would be.
  - Long-only by design (QC): the paper's headline is the decile
    SPREAD; a long-only low-MAX book keeps full market beta, so its
    Sharpe-vs-SPY comparison — not the spread — is the honest test of
    the QC claim. Both are reported.

DRAWDOWN ANATOMY:
  (OBSERVED on our 2015-02-27 -> 2026-10-09 S&P 500 PIT window,
  gross of costs, close-to-close, financing at 0 per A4.)
  - Episode 1 (deepest, both modes): COVID crash. maxvix_levered
    peak 2020-02-05 -> trough 2020-03-23, -36.52%, recovered
    2020-08-04. maxvix_unlevered -34.89% over the same episode;
    SPY -34.10% (peak-to-trough on the same window). Mechanism:
    entering February the VIX was ~15, so the levered book carried
    near-maximum 1.5x gross into the fastest crash in the sample;
    the VIX did not cross 30 until the drawdown was well advanced,
    and by construction the overlay only delevers TO 1.0x — it can
    never go defensive. The low-MAX names fell slightly less than
    the market; leverage more than ate the difference. Lesson: the
    overlay scales exposure on a LAGGING fear gauge — it is a
    return amplifier in calm regimes, not drawdown protection,
    exactly backwards from how "VIX scaling" is usually sold.
    [observed]
  - Episode 2: the 2022 bear and its long tail. maxvix_levered
    peak 2022-04-20 -> trough 2023-10-27, -24.47%, recovered only
    2024-07-17 — the trough lands a full YEAR after SPY's Oct 2022
    bottom. Mechanism: the rate-shock bear itself was survivable
    (defensives + leverage bleeding off as VIX sat in the 20s-30s),
    but the 2023 recovery was led by exactly the high-MAX mega-cap
    growth names the book structurally avoids, so the book kept
    sliding while the market rallied. Lesson: long-only, floor
    leverage 1.0x, no cash leg — the book cannot sit a regime out,
    and a wrong-signed cross-section turns recoveries into
    drawdowns. [observed]
  - Episode 3 (structural, the real killer): the slow bleed of
    2015-2026 opportunity cost. The book's MaxDD is a crash number,
    but its SHORTFALL is a grind: 7.24%/yr unlevered vs SPY's
    11.91%/yr over 11.6 years compounds to ending wealth ~2.25x vs
    ~3.68x per $1. A third drawdown — peak 2024-11-29 -> trough
    2025-11-05, -21.99%, NOT recovered by 2026-10-09 — is the same
    grind in drawdown form (the book fell through the 2025 AI-led
    rally it did not own). Mechanism: bottom-MAX in large caps =
    anti-momentum / low-vol defensives during the strongest
    sustained high-MAX (lottery) bull run in decades. Lesson: on a
    large-cap universe in a momentum-led bull, "avoid the
    lotteries" is a short position in the era's winning factor.
    [observed]

WHERE TO FIND RESULTS:
  - Sandbox: research/sandbox/sandbox_strategy_maxvix.py (this file)
  - Validation CSV: research/sandbox/data/maxvix_validation.csv
    (written by run_validation())
  - Literature: docs/literature/web/quantconnect-maxvix/ (source.md
    claims ledger + page-copy.md full text capture + paper-page.pdf);
    Bali et al. (2011) full text paywalled — abstract saved in the
    source.md ledger and logged in docs/literature/DOWNLOAD_LOG.md.
  - Headline (2015-02-27 -> 2026-10-09, S&P 500 PIT, gross, A1-A6):
      maxvix_levered:    CAGR 8.90%, Sharpe 0.49 (repo utils;
                         0.56 standard daily, rf=0), Vol 18.25%,
                         MaxDD -36.52%
      maxvix_unlevered:  CAGR 7.24%, Sharpe 0.48 (0.54 std),
                         Vol 15.08%, MaxDD -34.89%
      SPY (same window): CAGR 11.91%, Sharpe 0.68 (0.73 std),
                         MaxDD -34.10%
      top-MAX diagnostic (unlevered, NOT a mode): CAGR 19.61%,
                         Sharpe 0.62, Vol 31.80%, MaxDD -46.73%
      low-minus-top MAX spread: -14.21%/yr, t = -1.98 (140 months)
      levered at 300bp borrow: CAGR 7.68%, Sharpe 0.42
      leverage: mean gross 1.38x; 36% of days at 1.5x, 5% at 1.0x
      selection turnover 9.69x/yr one-way (both modes; leverage
      rescaling adds more) — transaction costs are unmodeled and at
      this churn would widen the shortfall further.
  - Claimed (QC, Jan 1998 - Jun 2026, full US universe): strategy
    Sharpe 0.57 vs SPY 0.335. Ours does NOT replicate the claim on
    our universe/window: the levered Sharpe level (0.56 std) is
    coincidentally near 0.57, but SPY's Sharpe on 2015-2026 is 0.73,
    so the strategy UNDERPERFORMS its benchmark by ~0.17-0.19 Sharpe
    — the claimed +0.235 gap is absent and the decile spread's sign
    is reversed.
  - VERDICT (2026-10-22): NEGATIVE on the repo's S&P 500 PIT
    2015-2026 stack — honest negative, mechanism identified (see
    WHEN IT DOESN'T / DRAWDOWN Episode 3). This does NOT falsify
    Bali et al. (1962-2005, all-US incl. small caps) or QC's
    full-universe 1998-2026 run, neither of which our data can
    reproduce (A1/A3); it falsifies the strategy AS PORTABLE to a
    large-cap universe in a momentum-led bull window. Not a
    promotion candidate. Keep as a documented negative.
  - Not in the paper map (sandbox only; promotion is on Maulin's
    review).

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs. The
  load-bearing labels are A1 (cap filter = membership proxy), A3
  (window starts 2015, not 1998) and A4 (leverage financed at 0 —
  any change to financing MUST update SOURCE, the levered headline
  numbers, and the borrow sensitivity together). The NEGATIVE
  verdict is window/universe-specific: if a longer or broader panel
  ever becomes available, re-run before citing it. When in doubt,
  mark a section "needs review" rather than leaving it wrong.
"""

import logging
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from data.investable_universe import members_on
from result import AlgoResult

log = logging.getLogger(__name__)

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_ohlcv.parquet", "spy_daily.parquet"],
    "csv": ["vix_cache.csv", "membership/sp500.csv", "sp500_sectors.csv"],
}

# ============================================================
# QC RULE CONSTANTS (verified against the post, 2026-10-22)
# ============================================================
MAX_TOP = 5  # MAX(5): average the 5 largest daily returns
MAX_WINDOW = 21  # trailing trading days for the MAX factor
MAX_HOLD = 25  # portfolio size cap (selection = min(25, n//10))
PRICE_MIN = 5.0  # price > $5
ADV_MIN = 5_000_000  # 21-day average dollar volume >= $5m
VIX_LO = 15.0  # leverage 1.5x at/below
VIX_HI = 30.0  # leverage 1.0x at/above
LEV_MAX = 1.5
MIN_ELIGIBLE = 50  # skip signals with a thinner cross-section


def leverage_from_vix(vix: float) -> float:
    """QC piecewise-linear VIX leverage schedule (post formula,
    verbatim): 1.5 at VIX <= 15, linear to 1.0 at VIX >= 30."""
    if pd.isna(vix) or vix >= VIX_HI:
        return 1.0
    if vix <= VIX_LO:
        return LEV_MAX
    return LEV_MAX - (vix - VIX_LO) / (VIX_HI - VIX_LO) * (LEV_MAX - 1.0)


# ============================================================
# MODE REGISTRY
# ============================================================
MAXVIX_MODE_REGISTRY = {
    "maxvix_levered": {
        "label": "MAX effect, bottom-MAX(5) decile (cap 25, EW) with "
        "VIX leverage scaling 1.5x->1.0x (QC #20886 as published)",
        "tickers": {"cash": "BIL"},
        "levered": True,
        "citation": (
            "QuantConnect Research #20886 (2026) overlaying Bali, "
            "Cakici & Whitelaw (2011, JFE 99(2)): monthly long-only "
            "bottom-MAX(5) decile, cap 25, equal-weight; leverage "
            "1.5x at VIX<=15 linear to 1.0x at VIX>=30. Claimed "
            "Sharpe 0.57 vs SPY 0.335 (1998-Jun 2026). Labeled "
            "reconstruction on S&P 500 PIT 2015-2026 (A1-A6)."
        ),
    },
    "maxvix_unlevered": {
        "label": "MAX effect control: bottom-MAX(5) decile (cap 25, "
        "EW) at 1.0x — isolates the MAX effect from the overlay",
        "tickers": {"cash": "BIL"},
        "levered": False,
        "citation": (
            "Control leg for QC #20886: identical selection, no VIX "
            "leverage. The levered-minus-unlevered gap prices the "
            "overlay; the unlevered-vs-SPY gap prices the MAX effect."
        ),
    },
}

MODE_REGISTRY = MAXVIX_MODE_REGISTRY


# ============================================================
# DATA LOADING
# ============================================================
_panel_cache = {}


def _load_panels():
    if "close" in _panel_cache:
        return (_panel_cache["close"], _panel_cache["volume"], _panel_cache["vix"], _panel_cache["reit"])
    ohlcv = pd.read_parquet(ensure_cache("sp500_ohlcv.parquet"))
    close = ohlcv["Close"].sort_index()
    volume = ohlcv["Volume"].reindex_like(close)
    close = close[~close.index.duplicated(keep="first")]
    volume = volume.reindex(close.index)
    # Datetime-resolution convention (Oct 17 2026): normalize to
    # datetime64[ns], tz-naive, on every panel before any alignment.
    close.index = pd.to_datetime(close.index).tz_localize(None)
    close.index = close.index.astype("datetime64[ns]")
    volume.index = close.index
    close.columns = [c.replace(".", "-") for c in close.columns]
    volume.columns = close.columns

    vix_raw = pd.read_csv(ensure_cache("vix_cache.csv"), parse_dates=["Date"])
    vix = vix_raw.set_index("Date")["^VIX"].sort_index()
    vix.index = pd.to_datetime(vix.index).tz_localize(None)
    vix.index = vix.index.astype("datetime64[ns]")

    # A2: REIT proxy = current-snapshot GICS "Real Estate" sector.
    sec = pd.read_csv(ensure_cache("sp500_sectors.csv"))
    sec["ticker"] = sec["ticker"].str.replace(".", "-", regex=False)
    reit = set(sec.loc[sec["sector"] == "Real Estate", "ticker"])

    _panel_cache.update({"close": close, "volume": volume, "vix": vix, "reit": reit})
    return close, volume, vix, reit


def _leverage_series(index: pd.DatetimeIndex) -> pd.Series:
    """Daily leverage from the VIX close (A5: recomputed daily).
    VIX is forward-filled onto trading days; the value used for day
    t's weights is the VIX close known at t (AlgoResult then holds
    the weights over (t, t+1] — no lookahead)."""
    _, _, vix, _ = _load_panels()
    v = vix.reindex(index).ffill()
    return v.map(leverage_from_vix).astype(float)


# ============================================================
# STRATEGY
# ============================================================
class MaxVixAlgo(Algo):
    PIT_MANAGED_UNIVERSE = True  # loads own panel; runner supplies minimal frame
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "MaxVixAlgo":
        key = mode.lower()
        if key not in MAXVIX_MODE_REGISTRY:
            raise ValueError(f"Unknown MAXVIX mode: {mode}")
        cfg = MAXVIX_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return MaxVixAlgo(
            mode=key,
            tickers=tickers,
            levered=kwargs.pop("levered", cfg["levered"]),
            **kwargs,
        )

    def __init__(self, mode="maxvix_levered", tickers=None, levered=True, index="sp500", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        # Ticker ROLES live in config; logic never uses ticker literals.
        self.tickers = dict(tickers) if tickers else {}
        self.levered = bool(levered)
        self.index = index
        self.investable = []
        self._picks = {}  # month -> bottom-MAX picks (the book)
        self._picks_top = {}  # month -> top-MAX picks (diagnostic)
        self._elig_n = {}  # month -> eligible cross-section size
        self._first_signal = None

    # --------------------------------------------------------
    def _compute_monthly_weights(self, close, volume):
        """Bottom-MAX(5) monthly selection weights (unscaled, sum 1).
        Also records the top-MAX mirror book for the spread diagnostic."""
        rets = close.pct_change(fill_method=None)
        adv21 = (close * volume).rolling(MAX_WINDOW, min_periods=MAX_WINDOW).mean()
        any_px = close[close.notna().any(axis=1)]
        sig_dates = any_px.groupby(any_px.index.to_period("M")).tail(1).index
        sig_dates = pd.DatetimeIndex(sorted(sig_dates.unique()))
        sig_dates = pd.to_datetime(sig_dates).tz_localize(None)
        sig_dates = sig_dates.astype("datetime64[ns]")

        _, _, _, reit = _load_panels()
        tickers = list(close.columns)
        self.investable = tickers
        B = pd.DataFrame(0.0, index=sig_dates, columns=tickers)

        for T in sig_dates:
            loc = close.index.get_loc(T)
            if loc < MAX_WINDOW:
                continue  # need 21 daily returns ending at T
            win = rets.iloc[loc - MAX_WINDOW + 1 : loc + 1]
            if win.shape[0] < MAX_WINDOW:
                continue
            valid = win.notna().sum(axis=0) >= MAX_WINDOW
            # MAX(5): mean of the 5 largest daily returns in the window.
            wv = win.values
            order = np.sort(np.where(np.isnan(wv), -np.inf, wv), axis=0)
            top = order[-MAX_TOP:]
            max5 = pd.Series(np.where(np.isfinite(top), top, np.nan).mean(axis=0), index=close.columns)
            max5 = max5.where(valid)
            try:
                pit = set(members_on(self.index, T.date().isoformat()))
            except FileNotFoundError as e:
                raise RuntimeError(str(e)) from e
            px_T, adv_T = close.loc[T], adv21.loc[T]
            elig = [
                t
                for t in tickers
                if t in pit
                and t not in reit
                and pd.notna(px_T[t])
                and px_T[t] > PRICE_MIN
                and pd.notna(adv_T[t])
                and adv_T[t] >= ADV_MIN
                and pd.notna(max5[t])
            ]
            if len(elig) < MIN_ELIGIBLE:
                continue
            ranked = max5[elig].sort_values()  # ascending: calm first
            n_sel = min(MAX_HOLD, len(ranked) // 10)  # QC, verbatim
            longs = ranked.index[:n_sel].tolist()
            tops = ranked.index[-n_sel:].tolist()
            self._picks[T] = longs
            self._picks_top[T] = tops
            self._elig_n[T] = len(elig)
            B.loc[T, longs] = 1.0 / len(longs)
        B = B.loc[B.abs().sum(axis=1) > 1e-12]
        # No zero-filling through the warmup: rows before the first
        # valid signal (21 return-days + filters) do not exist.
        self._first_signal = B.index[0] if len(B) else None
        self._B_monthly = B
        return B

    def compute_valid_start_date(self, prices_daily):
        if getattr(self, "_first_signal", None) is not None:
            return self._first_signal
        return prices_daily.index[0]

    def run_daily_direct(self, close, volume, initial_wealth=1.0) -> AlgoResult:
        B_m = self._compute_monthly_weights(close, volume)
        if B_m.empty:
            raise ValueError("No valid MAXVIX signals in sample.")
        start = self.compute_valid_start_date(close)
        px = close.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_m.reindex(px.index).ffill().fillna(0.0).reindex(columns=self.investable)
        if self.levered:
            # A4/A5: gross exposure scaled daily by L(VIX close);
            # borrowed fraction financed at 0 (AlgoResult rf_rate=0).
            lev = _leverage_series(px.index).reindex(px.index).ffill().fillna(1.0)
            B_d = B_d.mul(lev, axis=0)
            self._lev = lev
        # AlgoResult shifts B by 1 day internally (Convention A):
        # weights decided at close t are held over (t, t+1].
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # single-stock sleeve: load constituent panel internally
        close, volume, _, _ = _load_panels()
        return self.run_daily_direct(close, volume)


# ============================================================
# VALIDATION HELPERS
# ============================================================
def _std_sharpe(equity: pd.Series) -> float:
    """Standard daily Sharpe, rf = 0 (comparable to QC's platform
    Sharpe in construction; repo compute_stats Sharpe = CAGR/vol
    convention is reported alongside, labeled)."""
    r = equity.pct_change().dropna()
    return float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else float("nan")


def _equity_from_monthly(B_m: pd.DataFrame, close: pd.DataFrame, leverage: pd.Series = None) -> pd.Series:
    """Standalone equity for a monthly weight frame (diagnostic books
    that are not modes). Same Convention-A timing as AlgoResult."""
    start = B_m.index[0]
    px = close.loc[start:].sort_index()
    B_d = B_m.reindex(px.index).ffill().fillna(0.0)
    if leverage is not None:
        B_d = B_d.mul(leverage.reindex(px.index).ffill().fillna(1.0), axis=0)
    X = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
    r = ((X - 1.0) * B_d.shift(1)).sum(axis=1)
    return (1.0 + r.fillna(0.0)).cumprod()


def _dd_episodes(equity: pd.Series, top_n: int = 3):
    """Top peak->trough drawdown episodes (non-overlapping)."""
    eq = equity.dropna()
    dd = eq / eq.cummax() - 1.0
    episodes, work = [], dd.copy()
    for _ in range(top_n):
        if work.empty or work.min() >= -1e-12:
            break
        trough = work.idxmin()
        peak = eq.loc[:trough].idxmax()
        depth = float(work.loc[trough])
        after = eq.loc[trough:]
        rec = after[after >= eq.loc[peak]]
        recovered = rec.index[0] if len(rec) else None
        episodes.append({"peak": peak, "trough": trough, "depth": depth, "recovered": recovered})
        work = work.loc[trough:]
        work = work[work.index > trough]
        # restart drawdown accounting after the trough
        if len(work):
            seg = eq.loc[work.index]
            work = seg / seg.cummax() - 1.0
    return episodes


# ============================================================
# VALIDATION
# ============================================================
def run_validation():
    """Ours vs claimed, on the overlapping window our data supports.

    (a) Headline: levered + unlevered vs SPY on the SAME window
        (QC claim: 0.57 vs 0.335, 1998-Jun 2026, full US universe).
    (b) MAX-effect diagnostic: low-minus-top MAX decile spread
        (Bali et al.'s headline is the spread: > +1%/mo in
        1962-2005; the QC long-only claim inherits its sign).
    (c) Leverage accounting: overlay contribution + 300bp borrow
        sensitivity (A4).
    """
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    print("=" * 72)
    print("MAXVIX — validation (QC #20886 / Bali-Cakici-Whitelaw 2011,")
    print("labeled reconstruction, S&P 500 PIT; deviations A1-A6)")
    print("=" * 72)
    print("Claimed (QC, 1998-Jun 2026, full US universe): Sharpe 0.57 vs SPY 0.335")

    close, volume, _, _ = _load_panels()
    results, equities = {}, {}
    algos = {}
    for mode in MAXVIX_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        algo = MaxVixAlgo.from_registry(mode)
        res = algo.run(None)
        eq = res.equity
        if isinstance(eq, pd.DataFrame):
            eq = eq.iloc[:, 0]
        stats = compute_stats(eq)
        B_m = res.B.loc[res.B.abs().sum(axis=1) > 1e-12]
        # Monthly selection turnover (weight changes at signal rows,
        # leverage rescaling excluded — labeled in the docstring).
        sig_rows = B_m.loc[B_m.index.isin(algo._B_monthly.index)]
        to_ann = float((algo._B_monthly.diff().abs().sum(axis=1).mean() / 2.0) * 12.0)
        lev_note = ""
        if algo.levered:
            lev = algo._lev
            lev_note = (
                f"  leverage mean {lev.mean():.2f}x, "
                f"at 1.5x {(lev == 1.5).mean():.0%} of days, "
                f"at 1.0x {(lev == 1.0).mean():.0%}"
            )
        print(
            f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"CAGR {stats['CAGR']:.2%}  Sharpe(utils) "
            f"{stats['Sharpe']:.2f}  Sharpe(std,rf0) "
            f"{_std_sharpe(eq):.2f}  Vol {stats['Vol']:.2%}  "
            f"MaxDD {stats['MaxDD']:.2%}"
        )
        print(
            f"  signals {len(algo._picks)}  avg eligible "
            f"{np.mean(list(algo._elig_n.values())):.0f}  avg picks "
            f"{np.mean([len(v) for v in algo._picks.values()]):.0f}  "
            f"selection turnover {to_ann:.2f}x/yr{lev_note}"
        )
        equities[mode] = eq
        algos[mode] = algo
        results[mode] = {
            "CAGR": stats["CAGR"],
            "Sharpe": stats["Sharpe"],
            "Sharpe_std": _std_sharpe(eq),
            "Vol": stats["Vol"],
            "MaxDD": stats["MaxDD"],
            "start": str(eq.index[0].date()),
            "end": str(eq.index[-1].date()),
            "signals": len(algo._picks),
            "avg_eligible": float(np.mean(list(algo._elig_n.values()))),
            "turnover": to_ann,
        }

    # (a) SPY benchmark on the identical window.
    spy = pd.read_parquet(ensure_cache("spy_daily.parquet"))["close"].sort_index()
    spy.index = pd.to_datetime(spy.index).tz_localize(None)
    spy.index = spy.index.astype("datetime64[ns]")
    win = equities["maxvix_unlevered"].index
    spy_eq = spy.reindex(win).ffill()
    spy_eq = spy_eq / spy_eq.iloc[0]
    s_stats = compute_stats(spy_eq)
    print("\n--- SPY benchmark (same window) ---")
    print(
        f"  CAGR {s_stats['CAGR']:.2%}  Sharpe(utils) "
        f"{s_stats['Sharpe']:.2f}  Sharpe(std,rf0) "
        f"{_std_sharpe(spy_eq):.2f}  MaxDD {s_stats['MaxDD']:.2%}"
    )
    results["SPY"] = {
        "CAGR": s_stats["CAGR"],
        "Sharpe": s_stats["Sharpe"],
        "Sharpe_std": _std_sharpe(spy_eq),
        "MaxDD": s_stats["MaxDD"],
    }

    # (b) Decile-spread diagnostic: top-MAX mirror book (unlevered).
    algo0 = algos["maxvix_unlevered"]
    B_top = pd.DataFrame(0.0, index=algo0._B_monthly.index, columns=close.columns)
    for T, pk in algo0._picks_top.items():
        B_top.loc[T, pk] = 1.0 / len(pk)
    eq_top = _equity_from_monthly(B_top, close)
    t_stats = compute_stats(eq_top)
    print("\n--- top-MAX diagnostic (unlevered, NOT a mode) ---")
    print(
        f"  CAGR {t_stats['CAGR']:.2%}  Sharpe(utils) "
        f"{t_stats['Sharpe']:.2f}  Vol {t_stats['Vol']:.2%}  "
        f"MaxDD {t_stats['MaxDD']:.2%}"
    )
    results["TOPMAX_DIAGNOSTIC"] = {
        "CAGR": t_stats["CAGR"],
        "Sharpe": t_stats["Sharpe"],
        "Vol": t_stats["Vol"],
        "MaxDD": t_stats["MaxDD"],
    }
    m_lo = equities["maxvix_unlevered"].resample("ME").last().pct_change()
    m_hi = eq_top.resample("ME").last().pct_change()
    spr = (m_lo - m_hi).dropna()
    mu_ann = float(spr.mean() * 12.0)
    t_stat = float(spr.mean() / (spr.std() / np.sqrt(len(spr)))) if spr.std() > 0 else float("nan")
    print(
        f"  low-minus-top spread: {mu_ann:+.2%}/yr, t = {t_stat:+.2f} "
        f"over {len(spr)} months (paper 1962-2005: > +12%/yr)"
    )
    print(
        "  => "
        + (
            "MAX EFFECT SIGN CONFIRMED on this window"
            if mu_ann > 0
            else "MAX EFFECT SIGN REVERSED on this universe/window"
        )
    )
    results["SPREAD"] = {"mean_ann": mu_ann, "t_stat": t_stat, "n_months": len(spr)}

    # (c) Borrow-cost sensitivity for the levered mode (A4): charge
    # 300bp/yr on the borrowed fraction (gross - 1) day by day.
    algoL = algos["maxvix_levered"]
    eqL = equities["maxvix_levered"]
    gross = algoL._lev.reindex(eqL.index).ffill().fillna(1.0)
    borrowed = (gross.shift(1) - 1.0).clip(lower=0).fillna(0.0)
    r_net = eqL.pct_change().fillna(0.0) - borrowed * (0.03 / 252.0)
    eq_net = (1.0 + r_net).cumprod()
    n_stats = compute_stats(eq_net)
    print("\n--- levered at 300bp borrow (A4 sensitivity) ---")
    print(f"  CAGR {n_stats['CAGR']:.2%}  Sharpe(utils) {n_stats['Sharpe']:.2f}  MaxDD {n_stats['MaxDD']:.2%}")
    results["LEVERED_300BP_BORROW"] = {"CAGR": n_stats["CAGR"], "Sharpe": n_stats["Sharpe"], "MaxDD": n_stats["MaxDD"]}

    # Drawdown episodes for the docstring anatomy (observed).
    print("\n--- drawdown episodes (levered) ---")
    for ep in _dd_episodes(eqL, top_n=3):
        rec = ep["recovered"].date() if ep["recovered"] is not None else "not recovered"
        print(f"  peak {ep['peak'].date()} -> trough {ep['trough'].date()}  {ep['depth']:.2%}  recovered {rec}")

    gap = results["maxvix_levered"]["Sharpe_std"] - results["SPY"]["Sharpe_std"]
    verdict = (
        "NEGATIVE — levered Sharpe(std) "
        f"{results['maxvix_levered']['Sharpe_std']:.2f} vs SPY "
        f"{results['SPY']['Sharpe_std']:.2f} (gap {gap:+.2f}; "
        "claimed gap +0.235) and the low-minus-top spread is "
        f"{mu_ann:+.2%}/yr (sign reversed vs the paper) on "
        "S&P 500 PIT 2015-2026. Mechanism: bottom-MAX in large "
        "caps = defensive low-vol book short the era's winning "
        "high-MAX momentum names; the VIX overlay amplifies "
        "return and vol proportionally and cannot fix the sign."
        if gap < 0 and mu_ann < 0
        else "MIXED/PARTIAL — see printed numbers."
    )
    print(f"\nVERDICT: {verdict}")
    results["VERDICT"] = {"text": verdict}

    out_dir = os.path.join(HERE, "data")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "maxvix_validation.csv")
    rows = []
    for k, v in results.items():
        r = dict(v)
        r["mode"] = k
        rows.append(r)
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")
    return results


def main():
    run_validation()


if __name__ == "__main__":
    main()
