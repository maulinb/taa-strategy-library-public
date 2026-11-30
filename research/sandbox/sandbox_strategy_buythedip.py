#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BUY THE DIP (r/LETFs classic) — BestFolio implementation.

Daily QQQ RSI(14)/200-day-SMA hysteresis state machine:
oversold -> TQQQ, overheated -> SQQQ, momentum -> diversified risk-on
sleeve, fallback -> same sleeve with intermediate bonds for TQQQ.

SOURCE:
  - Site: BestFolio Research (practitioner source — the core concept is
    an r/LETFs / r/investing community classic; BestFolio's contribution
    is the implementation: explicit hysteresis bands, the SQQQ
    overheating leg, the diversified momentum sleeve, the fallback
    regime). NOT an academic paper.
  - Article: "Seven Leveraged Tactical Strategies: How They Work, What
    Breaks Them", https://bestfolio.app/blog/leveraged-tactical-strategies-release
    (published 2026-05-22, corrected through 2026-10-22; section 5).
    Captured 2026-10-22; literature copy at
    docs/literature/web/bestfolio-seven-leveraged/ (source.md + page
    copy).
  - Rules as published (verified verbatim against the post 2026-10-22),
    in priority order, on QQQ:
      1. Oversold:   RSI(14) < 29.7                    -> 100% TQQQ.
      2. Overheated: RSI(14) > 80.8                    -> 100% SQQQ.
      3. Momentum:   QQQ > 200-day SMA + 3%            -> TQQQ 20% /
                     DBMF 30% / UGL 10% / USMV 20% / ZROZ 20%.
      4. Fallback (everything else): the Momentum sleeve with the
         TQQQ slice swapped for intermediate bonds.
      "Hysteresis bands of about plus-or-minus 0.5 around each trigger
      reduce whipsaw at the regime boundaries."
  - Published numbers (post's performance table, corrected 2026-10-22):
      Buy the Dip Standard, 1985-2026: 24.90% CAGR / -76.23% MaxDD /
      0.93 Sharpe / 1.56 Sortino / 0.33 Calmar. The post attributes the
      -76.23% MaxDD to the October 1987 crash through 3x leverage.
      BestFolio's Sharpe is monthly, above cash; ours is daily, rf=0.
  - Labeled assumptions (the post leaves these open — each is flagged,
    none is silently guessed):
      A1 (fallback bond fund): the post names only "intermediate
         bonds" for the fallback sleeve's swapped TQQQ slice. We use
         IEI (iShares 3-7y Treasury) at the carried-over 20% weight —
         the same fund BestFolio's TQQQ/UPRO Trend defense uses for
         its intermediate-bond slice (IEI 20% there too).
      A2 (hysteresis mechanics): the post gives band WIDTH (+/-0.5)
         but not entry/exit mechanics. We implement sticky states:
         a state entered at its trigger persists until the signal
         retreats past the trigger MINUS the band — Oversold holds
         while RSI < 30.2 (= 29.7 + 0.5); Overheated holds while
         RSI > 80.3 (= 80.8 - 0.5); Momentum holds while QQQ >
         SMA200 x 1.025 (= 3% - 0.5%). Entry always requires the full
         published trigger. Priority order is re-evaluated daily
         subject to stickiness.
      A3 (RSI): Wilder's RSI(14) on QQQ daily adjusted closes (the
         standard reading of "RSI(14)"; the post does not specify the
         smoothing variant).
      A4 (execution): state at close t is held over t+1 (repo
         Convention A, B.shift(1)); daily rebalance to the state's
         target weights — the post's own shortcoming note says "daily
         rebalancing on a state machine generates frequent
         transactions", consistent with daily target weights.
      A5 (state seeding / path dependence): the state machine is
         seeded at the first day QQQ has a valid RSI + SMA200 (2000)
         and run forward continuously; tradable windows start later
         (see D1/D2) but inherit the state the machine had reached —
         the post itself warns the strategy is path-dependent and
         start dates change return paths. We do NOT re-seed at each
         window start.
      A6 (data integrity): missing closes are never forward-filled
         into synthetic flat returns. Daily percentage changes use
         fill_method=None; if any required tradable leg has a missing
         return after the common tradable start, validation stops with
         an explicit error rather than treating the missing session as
         zero or silently shifting the next return. In simulated mode,
         proxy chains are used strictly before each ETF's inception;
         a post-inception real-data gap is never patched with proxy data.
  - Our deviations:
      D1 (real-data window): the published 1985 start predates every
         leg (QQQ 1999, TQQQ/SQQQ 2010, DBMF 2019-05-08 is binding).
         Headline mode btd_standard uses REAL ETFs only and starts
         2019-05-09. Its window contains no 1987-style crash, so its
         MaxDD cannot reproduce the published -76.23% — that number
         is a simulated-history artifact by the post's own telling.
      D2 (simulated extension): mode btd_sim_ext follows the repo's
         labeled pre-inception convention (cf. goldenratiodualgate):
         TQQQ <- 3x QQQ total return - 0.95%/252 before 2010-02-11;
         SQQQ <- -3x QQQ - 0.95%/252 before 2010-02-11 (real SQQQ via
         Yahoo from inception); UGL <- 2x GLD - 0.95%/252 before
         2008-12-03; DBMF <- RYMFX (Rydex managed-futures fund, the
         same stand-in BestFolio used pre-2026-10-15 per their
         ballast article) before 2019-05-08; USMV <- SPY before
         2011-10-20 (crude: low-vol proxied by broad equity, labeled);
         ZROZ <- EDV before 2009-11-04 (extended-duration Treasuries,
         closest real cousin). All chains are RETURN-chained. The sim
         window starts at the first date every chained leg exists
         (RYMFX, 2007-02-22, is binding). Simulated legs are labeled
         wherever reported; the sim window is a diagnostic extension,
         NOT the headline.
      D3 (costs): gross of costs and taxes (post's convention).

ALGORITHM INTUITION:
  Two opposite RSI extremes get opposite leveraged bets: panic
  (RSI < 29.7) is bought at 3x because short-horizon Nasdaq oversold
  readings have historically snapped back violently; euphoria
  (RSI > 80.8) is shorted at -3x (via SQQQ) because readings that
  extreme have historically mean-reverted down. Between the extremes,
  the strategy is not a leveraged-Nasdaq bet at all: above the
  200-day + 3% trend threshold it holds a diversified risk-on sleeve
  (only 20% TQQQ, the rest managed futures / leveraged gold / low-vol
  equity / long bonds), and below it the same sleeve with the TQQQ
  slice swapped for intermediate bonds. The hysteresis bands exist so
  the machine does not flap across a trigger on noise. The bet:
  RSI extremes are liquidity/attention events that reverse, and the
  in-between regimes should be diversified rather than levered.

WHEN IT WORKS:
  V-shaped Nasdaq selloffs with fast recoveries (oversold entries near
  bottoms compound at 3x on the snap-back) and sharp blow-off tops
  that actually reverse (the SQQQ leg's only friendly regime).
  Trending bull markets keep it in the diversified Momentum sleeve,
  harvesting equity beta at reduced concentration.

WHEN IT DOESN'T:
  Slow grinds through the extremes: RSI < 29.7 in a sustained bear
  (2008, 2022) means catching a falling knife at 3x, repeatedly;
  RSI > 80.8 in a persistent melt-up means holding a decaying inverse
  LETF against a rising market — the post itself flags this ("holding
  SQQQ through a slow grind higher loses both ways"). Sustained
  crashes through leverage are the structural killer: the published
  -76.23% MaxDD is the 1987 crash taken at 3x in the Oversold state.
  Choppy sideways markets churn the state machine (bands mitigate,
  not eliminate) and daily rebalancing taxes compound.

PAPER-UNIQUE ITEMS:
  - The exact RSI triggers 29.7 / 80.8 (not round 30/70 or 30/80) —
    published constants, used verbatim.
  - The inverse leg: no other library strategy holds SQQQ on an
    overheating signal; the library's TQQQ files time leverage with
    trend gates, never with RSI extremes, and never short.
  - The diversified Momentum sleeve (20/30/10/20/20 across TQQQ /
    DBMF / UGL / USMV / ZROZ) as the DEFAULT state, with the Fallback
    defined as a one-slice swap of that sleeve — a construction with
    no in-library equivalent.
  - Explicit +/-0.5 hysteresis bands on every trigger (implemented as
    sticky states, A2).

DRAWDOWN ANATOMY:
  (Episodes 1-2 OBSERVED in our runs, 2026-10-22. The published
  -76.23% episode — Oct 1987 at 3x — is outside every window we can
  run; it is source-reported, not observed.)
  - Episode 1 (worst, sim window): 2008 crash week, -39.68% (peak
    2008-10-01 -> trough 2008-10-10). Mechanism: QQQ's RSI collapsed
    through 29.7 and the machine went 100% simulated-TQQQ (3x QQQ)
    into a still-falling market — 8 of the first 11 trading days of
    October were spent in OVERSOLD. This is the published strategy's
    structural failure mode in miniature (1987 at 3x, here 2008 at
    simulated 3x). The same stickiness then paid: the machine stayed
    oversold into the violent late-Oct/Nov snap-back and the
    Sep-Nov 2008 quarter netted +65.9% — knife-catching at 3x is a
    variance trade that shows both tails inside one quarter.
    [observed, on D2 simulated legs]
  - Episode 2 (worst, real window): Dec 2021 - Jan 2022 growth
    selloff, -15.15% (peak 2021-12-28 -> trough 2022-01-27).
    Mechanism: the machine sat in MOMENTUM/FALLBACK diversified
    sleeves — no leverage accident, just the sleeve's equity beta
    (TQQQ 20% + USMV 20%) plus ZROZ falling as rates rose. The full
    2022 calendar year cost the sim window only -1.33% (in-window
    MaxDD -14.35%): the Fallback sleeve (DBMF/RYMFX + UGL + bonds)
    did its 2022 job. [observed]
  - Episode 3: COVID crash (real window), in-window MaxDD -12.56%
    (Feb-Apr 2020) vs QQQ buy-hold's ~-30% peak-to-trough — the
    Fallback state (16 of 29 Feb-Mar trading days) plus 3 OVERSOLD
    days near the bottom cushioned the crash the design promises to
    cushion. [observed]
  - Structural note: OVERSOLD occupancy is only ~1.1-1.2% of days and
    OVERHEATED ~0.4-0.7% — the extreme states are rare and brief;
    ~72-79% of days are MOMENTUM. The published 24.90% CAGR is
    therefore mostly a diversified-sleeve return plus a handful of
    3x episodes, and its -76.23% MaxDD is one 1987 episode — both
    facts make window composition dominate any level comparison.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_buythedip.py
    (this file; NOT in the paper map — sandbox builds are logged on
    promotion, not before).
  - Source: BestFolio (2026), "Seven Leveraged Tactical Strategies",
    section 5 + performance table: 24.90% CAGR / -76.23% MaxDD /
    0.93 Sharpe, 1985-2026 (simulated LETFs).
  - Data: data/taa_prices.csv (QQQ/TQQQ/DBMF/UGL/USMV/ZROZ/IEI/GLD/
    EDV/SPY) via data/ensure_cache.py + SQQQ from Yahoo (not in the
    repo panel) + data/grdg_cta_proxy.csv (RYMFX, sim-mode DBMF
    stand-in) via ensure_cache.
  - Literature: docs/literature/web/bestfolio-seven-leveraged/
    (source.md + paper-page.md).
  - Validation (run_validation(), 2026-10-22; gross, Convention-A):
      btd_standard (REAL ETFs): 2019-05-10 -> 2026-10-22: 39.52%
        CAGR / 1.44 Sharpe / -15.15% MaxDD. States: MOMENTUM 78.5%,
        FALLBACK 20.0%, OVERSOLD 1.1%, OVERHEATED 0.4%; 67 state
        changes. QQQ buy-hold, same window: 20.85% / 0.89 / -35.12%
        — the machine beats buy-hold on all three stats in-window.
      btd_sim_ext (D2 labeled chains): 2008-01-31 -> 2026-10-22:
        30.19% / 1.16 / -39.68% (Oct-2008 episode). QQQ buy-hold,
        same window: 16.94% / 0.80 / -49.37%.
    vs published 24.90% / 0.93 / -76.23% (1985-2026): our CAGRs run
    ABOVE published (+5.3pp sim, +14.6pp real) and our MaxDDs are far
    shallower — the comparison is window-dominated in both
    directions: the published window's defining episodes (1987 crash
    = the -76.23%; the 2000-02 Nasdaq bust) are outside every window
    we can run, while our windows sit in the kindest Nasdaq regime
    on record (2019-2026 real; 2008-2026 sim, starting AFTER the
    dot-com bust). Never tune to close this gap.
    VERDICT: PARTIAL — the rule set and mechanism replicate (state
    machine behaves as published; beats QQQ buy-hold on return AND
    drawdown in both runnable windows; the Oct-2008 sim episode
    reproduces the published failure mode at smaller scale), but the
    published levels are inseparable from BestFolio's simulated
    1985-2007 history and cannot be confirmed or refuted on real
    data. A1 (IEI fallback) and A2 (hysteresis mechanics) remain
    labeled assumptions the source text cannot settle.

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

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import numpy as np
import pandas as pd

from algo import Algo  # noqa: E402,F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402

# ---------------------------------------------------------------------------
# MODE REGISTRY (ticker roles are per-algorithm, per the standing convention)
# ---------------------------------------------------------------------------
LEG_ROLES = {
    "signal": "QQQ",
    "oversold_leg": "TQQQ",
    "overheated_leg": "SQQQ",
    "managed_futures": "DBMF",
    "levered_gold": "UGL",
    "low_vol": "USMV",
    "long_bonds": "ZROZ",
    "interm_bonds": "IEI",  # A1: post says only "intermediate bonds"
    "gold_underlying": "GLD",  # sim chain for UGL (D2)
    "duration_proxy": "EDV",  # sim chain for ZROZ (D2)
    "lowvol_proxy": "SPY",  # sim chain for USMV (D2)
}

BTD_MODE_REGISTRY = {
    "btd_standard": {
        "label": "Buy the Dip (headline): daily QQQ RSI(14) hysteresis "
        "state machine, REAL ETFs only (window starts when "
        "DBMF, the last leg, exists: 2019-05-09).",
        "tickers": dict(LEG_ROLES),
        "simulated": False,
        "citation": (
            "BestFolio (2026), 'Seven Leveraged Tactical Strategies' "
            "sec. 5: Buy the Dip Standard, 1985-2026: 24.90% CAGR / "
            "-76.23% MaxDD / 0.93 Sharpe (simulated LETFs)."
        ),
    },
    "btd_sim_ext": {
        "label": "Buy the Dip, labeled simulated extension (D2 chains): "
        "TQQQ/SQQQ/UGL simulated from underlyings pre-inception, "
        "DBMF<-RYMFX, USMV<-SPY, ZROZ<-EDV; window from 2007.",
        "tickers": dict(LEG_ROLES),
        "simulated": True,
        "citation": (
            "Diagnostic extension of btd_standard under the repo's "
            "labeled pre-inception convention (cf. "
            "strategy_goldenratiodualgate.py D2). NOT the headline."
        ),
    },
}

MODE_REGISTRY = BTD_MODE_REGISTRY

RSI_N = 14
RSI_OVERSOLD = 29.7
RSI_OVERHEATED = 80.8
SMA_DAYS = 200
MOMENTUM_BONUS = 0.03  # QQQ > SMA200 * 1.03
HYSTERESIS = 0.5  # RSI points / SMA fraction points (A2)
LETF_FEE = 0.0095  # synthetic LETF expense drag, per year (D2)
TQQQ_INCEPT = "2010-02-11"
SQQQ_INCEPT = "2010-02-11"  # Yahoo's first SQQQ close in our pull
UGL_INCEPT = "2008-12-03"
DBMF_INCEPT = "2019-05-08"
USMV_INCEPT = "2011-10-20"
ZROZ_INCEPT = "2009-11-04"

PUBLISHED = {"cagr": 0.2490, "maxdd": -0.7623, "sharpe": 0.93, "window": "1985-2026"}


# State target weights (fractions), keyed by leg ticker.
def _targets(tk: dict) -> dict:
    mom = {
        tk["oversold_leg"]: 0.20,
        tk["managed_futures"]: 0.30,
        tk["levered_gold"]: 0.10,
        tk["low_vol"]: 0.20,
        tk["long_bonds"]: 0.20,
    }
    fb = dict(mom)
    del fb[tk["oversold_leg"]]
    fb[tk["interm_bonds"]] = 0.20  # A1: IEI at the swapped 20%
    return {
        "OVERSOLD": {tk["oversold_leg"]: 1.0},
        "OVERHEATED": {tk["overheated_leg"]: 1.0},
        "MOMENTUM": mom,
        "FALLBACK": fb,
    }


@dataclass
class BuyTheDipResults:
    B: pd.DataFrame  # daily signal-date weights (Convention A)
    X: pd.DataFrame  # gross leg returns (1 + r)
    equity: pd.Series
    states: pd.Series  # state per signal date


def _wilder_rsi(close: pd.Series, n: int = RSI_N) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)
    avg_gain = gain.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    avg_loss = loss.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    rsi = 100.0 - 100.0 / (1.0 + rs)
    return rsi.where(avg_loss.notna())


def _load_panel(tk: dict) -> pd.DataFrame:
    """Daily adjusted closes: repo panel + SQQQ from Yahoo."""
    path = ensure_cache("taa_prices.csv")
    need = sorted(set(tk.values()) - {"SQQQ"})
    px = pd.read_csv(path, index_col=0, parse_dates=True, usecols=["Date"] + need)
    px.index = pd.to_datetime(px.index).tz_localize(None)
    px.index = px.index.as_unit("ns")
    px = px[~px.index.duplicated(keep="first")].sort_index()
    # SQQQ is not in the repo panel; pull from Yahoo (adjusted closes).
    import yfinance as yf

    sq = yf.download("SQQQ", start="2010-01-01", auto_adjust=True, progress=False)["Close"]
    if isinstance(sq, pd.DataFrame):
        sq = sq.iloc[:, 0]
    sq.index = pd.to_datetime(sq.index).tz_localize(None)
    sq.index = sq.index.as_unit("ns")
    px["SQQQ"] = sq
    px = px[px.index.dayofweek < 5]
    # Do not forward-fill missing closes: that manufactures zero returns,
    # extends stale observations into the RSI/SMA, and can hide data gaps.
    return px.replace(0, np.nan)


def _daily_returns(close: pd.Series) -> pd.Series:
    """Daily close returns without pandas' implicit missing-value padding."""
    return close.pct_change(fill_method=None)


def _pre_inception_chain(
    real_returns: pd.Series,
    synthetic_returns: pd.Series,
    inception: str,
) -> pd.Series:
    """Use proxy only before inception; preserve missing post-inception data."""
    post_inception = real_returns.index >= pd.Timestamp(inception)
    return real_returns.where(post_inception, synthetic_returns)


def _leg_returns(px: pd.DataFrame, tk: dict, simulated: bool) -> pd.DataFrame:
    """Daily leg returns; real ETFs, or D2 labeled chains if simulated."""
    idx = px.index
    qqq_r = _daily_returns(px[tk["signal"]])
    legs = pd.DataFrame(index=idx)

    def real_or(ticker, synth_r, incept):
        r = _daily_returns(px[ticker])
        if not simulated:
            return r
        # Synthetic returns are a pre-inception extension only.
        return _pre_inception_chain(r, synth_r, incept)

    fee_d = LETF_FEE / 252.0
    legs[tk["oversold_leg"]] = real_or(tk["oversold_leg"], 3.0 * qqq_r - fee_d, TQQQ_INCEPT)
    legs[tk["overheated_leg"]] = real_or(tk["overheated_leg"], -3.0 * qqq_r - fee_d, SQQQ_INCEPT)
    legs[tk["levered_gold"]] = real_or(
        tk["levered_gold"], 2.0 * _daily_returns(px[tk["gold_underlying"]]) - fee_d, UGL_INCEPT
    )
    legs[tk["long_bonds"]] = real_or(tk["long_bonds"], _daily_returns(px[tk["duration_proxy"]]), ZROZ_INCEPT)
    legs[tk["low_vol"]] = real_or(tk["low_vol"], _daily_returns(px[tk["lowvol_proxy"]]), USMV_INCEPT)

    dbmf_r = _daily_returns(px[tk["managed_futures"]])
    if simulated:
        cta_path = ensure_cache("grdg_cta_proxy.csv")
        rymfx = pd.read_csv(cta_path, index_col=0, parse_dates=True)
        rymfx.index = pd.to_datetime(rymfx.index).tz_localize(None)
        rymfx.index = rymfx.index.as_unit("ns")
        r_rymfx = _daily_returns(rymfx.iloc[:, 0])
        # RYMFX is a pre-inception proxy only; never mask a DBMF data gap
        # after the real ETF began trading.
        dbmf_r = _pre_inception_chain(dbmf_r, r_rymfx.reindex(idx), DBMF_INCEPT)
    legs[tk["managed_futures"]] = dbmf_r
    legs[tk["interm_bonds"]] = _daily_returns(px[tk["interm_bonds"]])
    return legs


def _state_machine(qqq: pd.Series, rsi: pd.Series, sma: pd.Series) -> pd.Series:
    """Sticky-state machine (A2), priority Oversold > Overheated >
    Momentum > Fallback, evaluated on days where RSI and SMA exist."""
    valid = rsi.notna() & sma.notna()
    dates = qqq.index[valid]
    states = []
    state = "FALLBACK"
    for t in dates:
        r = float(rsi.loc[t])
        above_mom = float(qqq.loc[t]) > float(sma.loc[t]) * (1.0 + MOMENTUM_BONUS)
        above_mom_hold = float(qqq.loc[t]) > float(sma.loc[t]) * (1.0 + MOMENTUM_BONUS - HYSTERESIS / 100.0)
        if r < RSI_OVERSOLD or (state == "OVERSOLD" and r < RSI_OVERSOLD + HYSTERESIS):
            state = "OVERSOLD"
        elif r > RSI_OVERHEATED or (state == "OVERHEATED" and r > RSI_OVERHEATED - HYSTERESIS):
            state = "OVERHEATED"
        elif above_mom or (state == "MOMENTUM" and above_mom_hold):
            state = "MOMENTUM"
        else:
            state = "FALLBACK"
        states.append(state)
    return pd.Series(states, index=dates, dtype=object)


def _stats(equity: pd.Series) -> dict:
    yrs = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = float(equity.iloc[-1] ** (1.0 / yrs) - 1.0) if yrs > 0 else 0.0
    r = equity.pct_change().dropna()
    vol = float(r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
    sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
    dd = equity / equity.cummax() - 1.0
    return {
        "cagr": cagr,
        "vol": vol,
        "sharpe": sharpe,
        "maxdd": float(dd.min()),
        "peak": equity.loc[: dd.idxmin()].idxmax(),
        "trough": dd.idxmin(),
    }


class BuyTheDip(Algo):
    """BestFolio Buy the Dip: daily QQQ RSI/SMA hysteresis state machine."""

    def __init__(self, simulated: bool = False, mode: str = "btd_standard", **kwargs):
        super().__init__(min_history_days=SMA_DAYS + RSI_N + 1, **kwargs)
        self.simulated = simulated
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "BuyTheDip":
        key = mode.lower()
        if key not in BTD_MODE_REGISTRY:
            raise ValueError(f"Unknown buythedip mode: {mode}")
        cfg = BTD_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return BuyTheDip(simulated=cfg["simulated"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> BuyTheDipResults:
        cfg = BTD_MODE_REGISTRY[self.mode]
        tk = cfg["tickers"]
        px = _load_panel(tk)
        qqq = px[tk["signal"]]
        rsi = _wilder_rsi(qqq)
        sma = qqq.rolling(SMA_DAYS).mean()
        states_all = _state_machine(qqq, rsi, sma)  # seeded 2000 (A5)
        legs = _leg_returns(px, tk, self.simulated)
        leg_cols = sorted(
            set(_targets(tk)["MOMENTUM"]) | set(_targets(tk)["FALLBACK"]) | {tk["oversold_leg"], tk["overheated_leg"]}
        )
        legs = legs[leg_cols]
        # Tradable window: every leg return exists (real mode: DBMF
        # inception binds; sim mode: RYMFX start binds). No zero-fill
        # through warmup — the window simply starts there.
        ok = legs.notna().all(axis=1) & states_all.reindex(legs.index).notna()
        start = legs.index[ok][0]
        idx = legs.index[legs.index >= start]
        # A post-start missing return is not a zero-return observation. Fail
        # closed rather than silently skipping/forward-filling a session.
        incomplete = legs.loc[idx].isna().any(axis=1)
        if incomplete.any():
            first_bad = incomplete[incomplete].index[0]
            raise ValueError(
                f"Buy the Dip panel has missing leg returns after tradable start: {first_bad.date()}"
            )
        states = states_all.reindex(idx)
        targets = _targets(tk)
        B = pd.DataFrame(0.0, index=idx, columns=leg_cols)
        for s, wmap in targets.items():
            rows = states[states == s].index
            for tkr, w in wmap.items():
                B.loc[rows, tkr] = w
        X = 1.0 + legs.loc[idx].fillna(0.0)
        port_r = (B.shift(1) * (X - 1.0)).sum(axis=1)
        equity = (1.0 + port_r).cumprod()
        # Keep the first signal-date row in B/X/states for the production
        # AlgoResult contract. AlgoResult applies Convention A itself via
        # B.shift(1); dropping this seed row would create a second lag.
        reported_equity = equity.loc[equity.index > start]
        return BuyTheDipResults(B=B, X=X, equity=reported_equity, states=states)


__all__ = ["BuyTheDip", "BTD_MODE_REGISTRY", "MODE_REGISTRY", "BuyTheDipResults", "run_validation"]


def run_validation() -> dict:
    """Real window + labeled sim window vs published (1985-2026,
    simulated by the source). State occupancy reported for both."""
    print("=" * 72)
    print("BUY THE DIP — validation")
    print(
        f"published ({PUBLISHED['window']}, simulated LETFs): "
        f"CAGR {PUBLISHED['cagr']:.2%} / Sharpe {PUBLISHED['sharpe']:.2f} "
        f"/ MaxDD {PUBLISHED['maxdd']:.2%} (1987 crash, per the post)"
    )
    print("=" * 72)
    out = {}
    for mode in BTD_MODE_REGISTRY:
        res = BuyTheDip.from_registry(mode).run()
        s = _stats(res.equity)
        occ = res.states.value_counts(normalize=True).to_dict()
        n_trans = int((res.states != res.states.shift(1)).sum())
        out[mode] = s
        print(
            f"{mode}: {res.equity.index[0].date()} -> "
            f"{res.equity.index[-1].date()}: CAGR {s['cagr']:.2%} / "
            f"Sharpe {s['sharpe']:.2f} / MaxDD {s['maxdd']:.2%} "
            f"(peak {s['peak'].date()} -> trough {s['trough'].date()})"
        )
        print(
            "  state occupancy: "
            + ", ".join(f"{k} {v:.1%}" for k, v in sorted(occ.items()))
            + f"; state changes {n_trans}"
        )
        tk = BTD_MODE_REGISTRY[mode]["tickers"]
        px = _load_panel(tk)
        q = px.loc[res.equity.index, tk["signal"]]
        bh = _stats(q / q.iloc[0])
        print(
            f"  QQQ buy-hold (same window): CAGR {bh['cagr']:.2%} / Sharpe {bh['sharpe']:.2f} / MaxDD {bh['maxdd']:.2%}"
        )
    return out


if __name__ == "__main__":
    run_validation()
