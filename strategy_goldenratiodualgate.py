#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Site: BestFolio Research (practitioner source — labeled reconstruction,
    NOT an academic paper).
  - Article: "A Backtest Has More Than One Start Date: Golden Ratio Rolling
    Starts", https://bestfolio.app/blog/golden-ratio-rolling-start-sensitivity
    (published 2026-08-19, updated 2026-10-18). Related full-rules article:
    "The Golden Ratio Dual Gate, In Full" (covers the original construction
    including the 2013 gate failure; strategy page:
    bestfolio.app/strategies/golden-ratio-dual-gate).
  - What the source specifies (frozen rules, quoted from the article):
      "The strategy checks its 2 gates daily. It takes 50% UPRO plus 10%
      each in SPMO, VBR, DBMF, GLD and TLT while both SPY and a TIPS canary
      are above their 200-day averages. Each gate has a band against churn:
      SPY switches on 1% above its average and off 1% below it, the TIPS
      canary at 0.1% either side. When either gate is off, it drops UPRO and
      holds 20% in each of the 5 diversifiers."
      "The price builder uses real ETFs where available and documented
      proxy chains before fund inception. ... the pre-2019 managed-futures
      sleeve rests on the BTOP50 index rather than a live fund."
  - Published numbers: backtest 2008-04-04 -> 2026-10-16, 20.5% CAGR
    headline (20.7% "through late July 2026" in the article intro); full
    daily backtest max drawdown -37.3%; rolling 5y CAGR 12.2%-33.0%
    (median 21.2%); rolling 10y CAGR 14.8%-26.7% (median 21.9%).
    Engine: "drift-until-flip-v1".
  - What we implemented (daily, signal at close t, Convention-A weights):
      Gate 1 (SPY):  state ON when close >= 1.01 x SMA200, OFF when
                     close <= 0.99 x SMA200, else HOLD prior state.
      Gate 2 (TIP):  state ON when close >= 1.001 x SMA200, OFF when
                     close <= 0.999 x SMA200, else HOLD prior state.
      Both ON  -> 50% UPRO / 10% SPMO / 10% VBR / 10% DBMF / 10% GLD /
                  10% TLT.
      Either OFF -> 20% each SPMO / VBR / DBMF / GLD / TLT (UPRO dropped).
      Execution: drift-until-flip — positions drift with market between
      gate flips; rebalance to target only on flip days. No costs in the
      base mode (the published rules state none).
  - Our deviations / documented assumptions:
      D1 (execution timing): the source's engine timing is undisclosed
         beyond "drift-until-flip-v1". We compute gates on daily closes and
         record Convention-A signal-date weights (the library runner
         applies the single one-day lag; our __main__ smoke applies
         B.shift(1) itself). Expect small timing differences vs BestFolio.
      D2 (pre-inception proxy chains — the source says "documented proxy
         chains" but we could not retrieve their exact chain, so ours is
         labeled): UPRO (incept 2009-06-23) -> 3x daily SPY total return
         minus 0.89%/252 expense drag before inception (standard
         leveraged-ETF simulation); SPMO (incept 2015-10-12) -> MTUM
         (2013-04-18+) -> SPY (before 2013-04-18); DBMF (incept
         2019-05-08) -> RYMFX (Rydex Managed Futures Strategy Fund, daily
         NAV from 2007). RYMFX is not arbitrary: BestFolio's own ballast
         article (Oct 2026) states "Until 15 October 2026 a Rydex fund
         stood in for managed futures from 2008 to 2020" — i.e. they used
         the same Rydex stand-in before switching to BTOP50. BTOP50 daily
         values are not freely downloadable, hence RYMFX. All chains are
         RETURN-chained (no level splices).
      D3 (gate seeding): on the first valid day (2008-04-04) each gate is
         seeded ON if close > SMA200 else OFF, then hysteresis applies.
      D4 (total-return closes): gates and legs use Yahoo adjusted
         (total-return) closes, the repo standard; the source does not say
         whether its SMAs are price- or TR-based.
      D5 (no costs): base mode is gross of costs; the source's 20.5%
         appears gross (no cost assumption stated).
  - Validation: measured 2026-10-21 (gross, Convention-A timing):
      grdg_base full 2008-04-04->2026-10-16: 19.68% CAGR / Sharpe 1.00 /
      MaxDD -37.01% (trough 2020-03-18); headline window ->2026-07-31:
      19.89% CAGR; both-on 61.2% of days; 101 gate flips.
      grdg_noband: 19.66% / 0.99 / -38.38% (183 flips — the bands save
      ~45% of flips for +0.02pp CAGR and -1.4pp MaxDD).
    vs published 20.5% CAGR / -37.3% MaxDD. Gap -0.6pp CAGR is within the
    documented deviations (D1 timing, D2 proxy chains — our RYMFX vs their
    BTOP50, synthetic UPRO/SPMO legs — D4 TR-vs-price SMAs). MaxDD
    replicates to 0.3pp. VERDICT: VALIDATED — recommend promotion.
  - PROMOTION (2026-10-21, at Maulin's direction): promoted from
    research/sandbox/sandbox_strategy_goldenratiodualgate.py to the root
    library as strategy_goldenratiodualgate.py (sandbox file kept as
    record). Re-validated on promotion day before the copy: the sandbox
    __main__ reproduced the measured numbers EXACTLY (grdg_base 19.68% /
    1.00 / -37.01%; grdg_noband 19.66% / 0.99 / -38.38%). Root changes
    are promotion-only, no logic change: DATA_SOURCES declaration +
    SELF_LOADING (the strategy self-loads via ensure_cache), REPO_ROOT
    fix for the root location, from_registry .copy(), and the
    DRAWDOWN ANATOMY / WHERE TO FIND RESULTS updates below.

ALGORITHM INTUITION:
  Two slow trend filters must agree before leverage is allowed. The SPY
  200-day gate is the classic equity-regime filter (in uptrends, carry
  3x equity via UPRO); the TIP 200-day canary is the diversifier —
  TIPS fall when real yields spike, which is exactly when both stocks
  AND nominal bonds fall together (2022), so the canary kills leverage
  before the correlation regime breaks the diversifier sleeve. The
  hysteresis bands (±1% / ±0.1%) exist purely to stop the gates
  flip-flopping on noise around the average. When either gate fails, the
  book drops the 3x equity leg and sits in an equal-weight 5-asset
  diversifier mix (momentum, small value, managed futures, gold, long
  Treasuries) — assets chosen to zig when leveraged equity zags. The
  bet: real diversification + occasional 3x equity compounding beats a
  static leveraged portfolio, because the gates keep the leverage out
  of the crashes that destroy constant-leverage strategies.

WHEN IT WORKS:
  Long equity uptrends with stable/falling real yields: both gates stay
  on, UPRO compounds at 3x, and the 50% diversifier sleeve dampens the
  leverage whipsaw. Gold + managed futures + TIPS-canary-off diversifier
  mix cushions inflation scares that don't break the equity trend.
  Works when regime switches are clean (2009-2019, 2023-2025 style).

WHEN IT DOESN'T:
  Whipsaw around the 200-day average: the bands help but a market that
  oscillates across ±1% for months flips the 50% UPRO leg repeatedly,
  and 3x daily leverage bleeds on every round trip (volatility decay).
  Fast crashes: the gates are 200-day averages — they confirm the
  downtrend weeks after it starts, so the UPRO leg eats the first leg
  down (2008, Mar 2020). 2022-style joint stock/bond drawdowns: the TIP
  canary catches the real-yield spike, but the diversifier sleeve itself
  (TLT especially) was the thing falling. [inferred]

PAPER-UNIQUE ITEMS:
  - The dual gate itself: SPY 200-day AND a TIPS (TIP) 200-day canary
    must both pass — distinct from the library's single-gate trend
    strategies (strategy_dualgate.py is TQQQ/TLT on SPY+QQQ gates with
    different bands and allocations; this is a different strategy).
  - Asymmetric hysteresis bands: ±1% on the equity gate but only ±0.1%
    on the TIPS canary (the canary is meant to be twitchy).
  - The 50/10/10/10/10/10 risk-on mix (levered core + equal diversifier
    satellites) vs the 20%x5 risk-off mix — the UPRO leg is the ONLY
    thing that changes between regimes.
  - Drift-until-flip execution (rebalance only on gate flips), not
    calendar rebalancing.
  - Daily cadence: labeled deviation from the repo's monthly convention
    (precedent: strategy_volatilityedge.py / sandbox_strategy_
    volatilityedge.py).

DRAWDOWN ANATOMY:
  (Episodes below are OBSERVED in our backtest, measured 2026-10-21 —
  they supersede the sandbox file's inferred episodes. Notably the
  strategy's worst drawdown is the 2020 COVID crash, NOT 2008.)
  - Episode 1: Feb-Mar 2020 COVID crash, -37.01% (the strategy MaxDD).
    Peak 2020-02-19 -> trough 2020-03-18. Cause: fast crash. Mechanism:
    the 200-day gates confirm the downtrend weeks after it starts, so
    the 50% UPRO leg (3x) rides the first leg down before the gates
    flip to the 20%x5 diversifier mix. Recovery: prior peak regained
    2020-09-02 (~5.5 months after the trough; gold + TLT + managed
    futures in the off-mix drove the rebound; 2020 full-year +19.0%).
    Lesson: gate lag into fast crashes is the strategy's price of
    admission. [observed]
  - Episode 2: 2010 flash-crash / euro-crisis whipsaw, -28.9% intra-year
    (2010 full-year still +5.7%). Mechanism: repeated gate flips around
    the 200-day averages in a sideways-violent market; 3x leverage
    bleeds on each round trip despite the hysteresis bands. [observed]
  - Episode 3: 2011 debt-ceiling / euro crisis, -23.0% intra-year,
    2011 full-year -10.8%. Mechanism: grinding bear with the diversifier
    sleeve (TLT aside) unable to offset repeated UPRO re-entries on
    false recoveries. [observed]
  - Also observed: 2008 GFC window (backtest starts 2008-04-04) was
    only -19.0% intra-year — the gates flipped off early enough that
    2008 was NOT the worst episode; 2022 inflation shock -16.0%
    intra-year / -12.2% full-year (the TIP canary dropped UPRO on the
    real-yield spike, as designed, but the 20%x5 sleeve's TLT leg fell
    with everything else — the canary protects against leverage, not
    against the diversifiers themselves falling). [observed]
  - Lesson: the gates control WHEN leverage is on, not how far the
    diversifier sleeve can fall; the -37% MaxDD is the price of
    200-day-gate lag into fast crashes. [observed]

WHERE TO FIND RESULTS:
  - Root file: strategy_goldenratiodualgate.py (promoted 2026-10-21);
    sandbox record kept at
    research/sandbox/sandbox_strategy_goldenratiodualgate.py.
  - Paper map: data/paper_algorithm_map.csv, one row per mode
    (strategy_goldenratiodualgate.py / grdg_base and
    strategy_goldenratiodualgate.py / grdg_noband).
  - Algorithm Strat spec: docs/specs/strategy_goldenratiodualgate.md.
  - CI test: tests/test_goldenratiodualgate.py.
  - Full library run: data/final_summary_report.csv (mode rows
    GoldenRatioDualGate_grdg_base / GoldenRatioDualGate_grdg_noband);
    scoped runner validation output:
    data/final_summary_report.strategy_goldenratiodualgate.csv.
  - Plots: plots/ (library dashboard plots).
  - Source: BestFolio (2026), "Golden Ratio Rolling Starts":
    20.5% CAGR 2008-04-04->2026-10-16, MaxDD -37.3% (daily).
  - Data: data/taa_prices.csv (SPY/TIP/UPRO/SPMO/VBR/DBMF/GLD/TLT/MTUM,
    Yahoo adjusted) + data/grdg_cta_proxy.csv (RYMFX daily; builder
    data/pull_grdg_inputs.py; registered in data/ensure_cache.py).
  - Literature: docs/literature/web/bestfolio-golden-ratio-dual-gate/
    (source.md + paper-page.md; no PDF — practitioner web source,
    captured 2026-10-21).
  - Validation run: see __main__ output below (run
    `python3 strategy_goldenratiodualgate.py` from the repo root).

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

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import numpy as np
import pandas as pd

from algo import Algo  # noqa: E402,F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402

# Explicit data sources (declare-then-use): the strategy self-loads its
# panel from data/taa_prices.csv plus the RYMFX proxy cache (registered
# in data/ensure_cache.py -> data/pull_grdg_inputs.py). SELF_LOADING
# (declare-then-use exempt); the runner's panel is ignored.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv", "grdg_cta_proxy.csv"],
}

# ---------------------------------------------------------------------------
# MODE REGISTRY (ticker roles are per-algorithm, per the standing convention)
# ---------------------------------------------------------------------------
GRDG_MODE_REGISTRY = {
    "grdg_base": {
        "label": "Golden Ratio Dual Gate (headline): daily SPY/TIP 200-day "
        "gates with ±1%/±0.1% hysteresis; both-on -> 50% UPRO + "
        "10%x5 diversifiers; either-off -> 20%x5 diversifiers; "
        "drift-until-flip; labeled pre-inception proxy chains.",
        "tickers": {
            "spy_gate": "SPY",
            "tip_canary": "TIP",
            "levered_equity": "UPRO",
            "momentum": "SPMO",
            "small_value": "VBR",
            "managed_futures": "DBMF",
            "gold": "GLD",
            "long_bonds": "TLT",
            "momentum_proxy": "MTUM",
            "cta_proxy": "RYMFX",
        },
        "band_spy": 0.01,
        "band_tip": 0.001,
        "citation": (
            "BestFolio (2026), 'Golden Ratio Rolling Starts': 20.5% CAGR 2008-04-04->2026-10-16, MaxDD -37.3% (daily)."
        ),
    },
    "grdg_noband": {
        "label": "Golden Ratio Dual Gate, NO hysteresis bands (sensitivity): "
        "gates flip at every SMA200 cross; quantifies what the "
        "±1%/±0.1% bands save in churn.",
        "tickers": {
            "spy_gate": "SPY",
            "tip_canary": "TIP",
            "levered_equity": "UPRO",
            "momentum": "SPMO",
            "small_value": "VBR",
            "managed_futures": "DBMF",
            "gold": "GLD",
            "long_bonds": "TLT",
            "momentum_proxy": "MTUM",
            "cta_proxy": "RYMFX",
        },
        "band_spy": 0.0,
        "band_tip": 0.0,
        "citation": ("Sensitivity variant of grdg_base: bands removed to measure the churn cost of band-less gating."),
    },
}

MODE_REGISTRY = GRDG_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"GoldenRatioDualGate": ["grdg_base", "grdg_noband"]}

START_DATE = "2008-04-04"  # BestFolio production backtest start
UPRO_INCEPT = "2009-06-23"
SPMO_INCEPT = "2015-10-12"
MTUM_INCEPT = "2013-04-18"
DBMF_INCEPT = "2019-05-08"
UPRO_EXPENSE = 0.0089  # UPRO expense ratio, for the synthetic leg


@dataclass
class GoldenRatioResults:
    B: pd.DataFrame  # signal-date weights (Convention-A; runner shifts +1)
    X: pd.DataFrame  # gross leg returns
    equity: pd.Series
    gates: pd.DataFrame  # spy_on / tip_on / both_on per signal date


def _load_panel(tickers: dict) -> tuple:
    """Load the ETF panel (taa_prices.csv) + RYMFX proxy (grdg_cta_proxy.csv).

    Returns (px, rymfx) DataFrames of adjusted closes on a common
    weekday calendar. Datetime keys normalized to datetime64[ns] (the
    repo's datetime-resolution convention).
    """
    taa_path = ensure_cache("taa_prices.csv")
    cta_path = ensure_cache("grdg_cta_proxy.csv")
    need = sorted(set(tickers.values()) - {"RYMFX"})
    px = pd.read_csv(taa_path, index_col=0, parse_dates=True, usecols=["Date"] + need)
    px.index = pd.to_datetime(px.index).tz_localize(None)
    px.index = px.index.as_unit("ns")
    px = px[~px.index.duplicated(keep="first")].sort_index()

    rymfx = pd.read_csv(cta_path, index_col=0, parse_dates=True)
    rymfx.index = pd.to_datetime(rymfx.index).tz_localize(None)
    rymfx.index = rymfx.index.as_unit("ns")
    rymfx = rymfx[~rymfx.index.duplicated(keep="first")].sort_index()

    common = px.index.intersection(rymfx.index)
    common = common[common.dayofweek < 5]
    return px.loc[common], rymfx.loc[common]


def _leg_returns(px: pd.DataFrame, rymfx: pd.Series, tk: dict) -> pd.DataFrame:
    """Daily leg returns with the labeled pre-inception proxy chains.

    All chains are RETURN-chained (no level splices):
      UPRO: real UPRO from 2009-06-23; before that 3x SPY TR minus
            0.89%/252 expense drag (D2).
      SPMO: real SPMO from 2015-10-12; MTUM 2013-04-18..2015-10-11;
            SPY before 2013-04-18 (D2).
      DBMF: real DBMF from 2019-05-08; RYMFX before (D2).
    """
    idx = px.index
    spy_r = px[tk["spy_gate"]].pct_change()

    upro_px = px[tk["levered_equity"]]
    upro_real = upro_px.pct_change()
    upro_synth = 3.0 * spy_r - UPRO_EXPENSE / 252.0
    use_real_upro = upro_real.notna() & (idx >= pd.Timestamp(UPRO_INCEPT))
    r_upro = upro_real.where(use_real_upro, upro_synth)

    spmo_px = px[tk["momentum"]]
    mtum_px = px[tk["momentum_proxy"]]
    r_spmo = spmo_px.pct_change()
    r_mtum = mtum_px.pct_change()
    use_mtum = (
        (spmo_px.isna() | (idx < pd.Timestamp(SPMO_INCEPT))) & mtum_px.notna() & (idx >= pd.Timestamp(MTUM_INCEPT))
    )
    r_spmo = r_spmo.where(~use_mtum, r_mtum)
    use_spy = spmo_px.isna() & (mtum_px.isna() | (idx < pd.Timestamp(MTUM_INCEPT)))
    r_spmo = r_spmo.where(~use_spy, spy_r)

    dbmf_px = px[tk["managed_futures"]]
    r_dbmf = dbmf_px.pct_change()
    r_rymfx = rymfx.iloc[:, 0].pct_change()
    # normalize both sides of the merge to datetime64[ns] (repo convention)
    r_rymfx.index = pd.to_datetime(r_rymfx.index).as_unit("ns")
    use_rymfx = dbmf_px.isna() | (idx < pd.Timestamp(DBMF_INCEPT))
    r_dbmf = r_dbmf.where(~use_rymfx, r_rymfx.reindex(idx))

    legs = pd.DataFrame(index=idx)
    legs["UPRO"] = r_upro
    legs["SPMO"] = r_spmo
    legs["VBR"] = px[tk["small_value"]].pct_change()
    legs["DBMF"] = r_dbmf
    legs["GLD"] = px[tk["gold"]].pct_change()
    legs["TLT"] = px[tk["long_bonds"]].pct_change()
    return legs


def _hysteresis_gate(close: pd.Series, sma: pd.Series, band: float) -> pd.Series:
    """Hysteresis gate: ON at >= (1+band)*SMA, OFF at <= (1-band)*SMA.

    band=0 degenerates to a plain cross (ON when close >= SMA).
    The input is assumed to start at the first SMA-valid day; the gate is
    seeded ON when close > SMA on that day, else OFF (D3), then holds
    through between-band stretches.
    """
    up = (1.0 + band) * sma
    dn = (1.0 - band) * sma
    sig = pd.Series(np.nan, index=close.index, dtype=float)
    sig[close >= up] = 1.0
    sig[close <= dn] = 0.0
    if pd.isna(sig.iloc[0]):
        sig.iloc[0] = 1.0 if close.iloc[0] > sma.iloc[0] else 0.0
    return (sig.ffill() == 1.0).fillna(False)


class GoldenRatioDualGate(Algo):
    """BestFolio (2026) Golden Ratio Dual Gate: daily SPY/TIP 200-day gates."""

    # Self-loading: run() ignores the runner's panel and loads its own
    # panel via ensure_cache (taa_prices.csv + grdg_cta_proxy.csv).
    SELF_LOADING = True

    def __init__(self, band_spy: float = 0.01, band_tip: float = 0.001, mode: str = "grdg_base", **kwargs):
        super().__init__(min_history_days=200, **kwargs)
        self.band_spy = band_spy
        self.band_tip = band_tip
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "GoldenRatioDualGate":
        key = mode.lower()
        if key not in GRDG_MODE_REGISTRY:
            raise ValueError(f"Unknown golden-ratio-dual-gate mode: {mode}")
        cfg = GRDG_MODE_REGISTRY[key].copy()
        kwargs.pop("mode", None)
        return GoldenRatioDualGate(band_spy=cfg["band_spy"], band_tip=cfg["band_tip"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> GoldenRatioResults:
        cfg = GRDG_MODE_REGISTRY[self.mode]
        tk = cfg["tickers"]
        px, rymfx = _load_panel(tk)
        legs = _leg_returns(px, rymfx, tk)

        spy = px[tk["spy_gate"]]
        tip = px[tk["tip_canary"]]
        spy_sma = spy.rolling(200).mean()
        tip_sma = tip.rolling(200).mean()

        # Signal dates: both SMAs valid and >= BestFolio's start.
        # No zero-filling through warmup: nothing before the first valid day.
        valid = spy_sma.notna() & tip_sma.notna()
        sig_idx = px.index[valid & (px.index >= pd.Timestamp(START_DATE))]
        spy_on = _hysteresis_gate(spy.loc[sig_idx], spy_sma.loc[sig_idx], self.band_spy)
        tip_on = _hysteresis_gate(tip.loc[sig_idx], tip_sma.loc[sig_idx], self.band_tip)
        both_on = spy_on & tip_on

        legs = legs.loc[sig_idx]

        cols = ["UPRO", "SPMO", "VBR", "DBMF", "GLD", "TLT"]
        tgt_on = pd.Series([0.5, 0.1, 0.1, 0.1, 0.1, 0.1], index=cols)
        tgt_off = pd.Series([0.0, 0.2, 0.2, 0.2, 0.2, 0.2], index=cols)

        # --- drift-until-flip: hold between flips, rebalance on flip days ---
        # cur holds the weights earning today's return. At each close: (1)
        # drift cur through today's leg returns, (2) if the gate state
        # flipped, rebalance to the new target. B[t] is the post-decision
        # weight (Convention-A: earns t+1).
        cur = pd.Series(0.0, index=cols)
        prev_state = None
        B_rows = []
        flips = 0
        for t in sig_idx:
            r_t = legs.loc[t].fillna(0.0)
            rp = float((cur * r_t).sum())
            denom = 1.0 + rp
            cur = cur * (1.0 + r_t) / denom if denom > 1e-12 else pd.Series(0.0, index=cols)
            state = bool(both_on.loc[t])
            if prev_state is None or state != prev_state:
                cur = (tgt_on if state else tgt_off).copy()
                flips += 1
            prev_state = state
            B_rows.append(cur.copy())
        B = pd.DataFrame(B_rows, index=sig_idx, columns=cols)

        port_ret = (B.shift(1) * legs).sum(axis=1).fillna(0.0)
        equity = (1.0 + port_ret).cumprod()
        gates = pd.DataFrame({"spy_on": spy_on, "tip_on": tip_on, "both_on": both_on})
        self._last_flips = flips
        return GoldenRatioResults(B=B, X=(1.0 + legs.fillna(0.0)), equity=equity, gates=gates)


__all__ = ["GoldenRatioDualGate", "GRDG_MODE_REGISTRY", "GoldenRatioResults", "MODE_REGISTRY"]

# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series, freq: int = 252):
        n = len(eq)
        yrs = n / freq
        cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0) if yrs > 0 else 0.0
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(freq)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, maxdd

    for _mode in GRDG_MODE_REGISTRY:
        _algo = GoldenRatioDualGate.from_registry(_mode)
        _res = _algo.run()
        _c, _s, _d = _stats(_res.equity)
        _hl = _res.equity.loc[: pd.Timestamp("2026-07-31")]
        _hc, _hs, _hd = _stats(_hl)
        _on = float(_res.gates["both_on"].mean())
        print(
            f"{_mode}: FULL {_res.equity.index[0].date()}->"
            f"{_res.equity.index[-1].date()}: CAGR={_c:.2%} Sharpe={_s:.2f} "
            f"MaxDD={_d:.2%} | headline-window CAGR(->2026-07-31)={_hc:.2%} "
            f"| both-on={_on:.1%} | flips={_algo._last_flips} "
            f"(n={len(_res.equity)})"
        )
    print("published: 20.5% CAGR 2008-04-04->2026-10-16, MaxDD -37.3%")
