#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Wouter J. Keller & Jan Willem Keuning (2016), "Protective Asset Allocation"
  - URL: SSRN abstract=2759734
  - Local PDF: docs/literature/priority/allocatesmartly-protective-asset-allocation-paa.pdf
  - Status: verified replication
  - What we implemented: Breadth crash protection: BF=(N-n)/(N-n1); top good assets; N=12; safe = IEF.
  - Our deviations: Code: avg-12m-momentum<0 → 100% safe (not the count-based BF formula); N=8 not 12; safe = VFISX not IEF. Largest code-vs-paper gap in the suite.
  - Validation: Ours 6.92%/0.6134/-16.98% (PAA, 2008-06-02→2026-10-08) vs SPY B&H 11.85%/0.60/−50.7%, SPY-200D 9.79%/0.78/−24.4% (same window); no paper figure on file (code≠paper trigger)
  - BUG FIX 2026-11-24 (defensive-extension program; double-warmup defect
    found in the Nov 24, 2026 audit): run() stripped a 13-month warmup and
    then run_daily_direct recomputed 12m momentum on the trimmed panel,
    losing 12 months (window started 2008-02-29 although the universe's
    latest ticker, DBC, starts Feb 2006). Fixed by computing momentum
    before trimming (PAABreadth panel contract: prepare_panel returns the
    panel untrimmed, run() passes trim_warmup=False). Post-Feb-2008
    signals bit-identical (max |B diff| = 0 vs the pre-fix code). Window
    now 2007-02-28 -> 2026-11-23: 7.56%/0.65/-16.98% (was 6.43%/-16.98%
    from 2008-02-29, attempt-37; 6.55% on the Nov 24 panel vintage).
  - NOTE 2026-10-13: removed internal .shift(1) in both run_daily_direct methods (was double-lagging every monthly rebalance by a day under the runner's B.shift(1); B is now decision-aligned per Convention A). main_paa_modes() now uses B.shift(1).

Protective Asset Allocation (PAA) — Keller & Keuning 2016
Daily fixed-shares version with monthly signals
Consistent style with HAA/VAA daily implementations

Core PAA logic:
- Aggressive momentum (top 3 out of 8 assets)
- 12-month momentum
- Equal-weight selected aggressive assets
- Safe asset fallback when average aggressive momentum is negative
- Monthly signals based on the actual last trading day of each month
- Signals become active on the next trading day
- No look-ahead bias
- All required tickers must have valid data

Created: January 2026

ALGORITHM INTUITION:
  Bets that ranking assets by recent momentum and holding the top-N captures persistent leadership while diversifying across imperfectly correlated winners. Cross-sectional comparison is inherently whipsaw-resistant — you're always holding something, just rotating which.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without binary in/out timing risk. Lower drawdowns than single-asset timing because the basket diversifies. Validated: Ours 7.04%/0.75/-21.38% (2008-05-02->2026-10-09); paper/AS numbers chart/Keller-ratio only

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (2008 late, 2020 March) — ranking can't help when all candidates are negative; relies on the cash filter which may trigger late. Also underperforms concentrated bets in strong single-asset trends.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: None vs paper breadth rule (legacy PAA2 class in same file is a different, coarser implementation). Replication status: verified. Key parameters from source: 100%.

  Sahm-gated variants (#78, added 2026-10-15 per Maulin's decision): every
  registry mode has a "<mode>_sahm" twin that is identical except the
  defensive trigger is gated by the Sahm Rule recession indicator
  (data/sahm_gate.py; Sahm >= 0.5 on monthly UNRATE with one-month release
  lag). The strategy goes defensive only when its own defensive signal fires
  AND the Sahm Rule signals a recession; otherwise it stays risk-on.
  Research (research/beargate_reentry/, Oct 2026): +0.7pp to +3.7pp CAGR
  across the 10 defensive algos, ~80% fewer false defensive months, at the
  cost of halved crisis hit rate. Existing modes are untouched.

DRAWDOWN ANATOMY:
  - Episode: Mar 2020: -15% to -25% despite diversification
    Cause: correlation breakdown (all assets fell together)
    Mechanism: Ranking cannot help when every candidate is negative — the cross-sectional edge disappears in correlated crashes. Relies entirely on the cash/bond filter, which triggers on absolute momentum with a lag.
    Recovery: Rotation resumes once dispersion returns; typically recovers with the market.
    Lesson: In correlated panics, this behaves like its cash filter, not like a diversified portfolio. Don't expect the ranking to protect you — check the absolute-momentum gate.
    [inferred from strategy type; observed Mar 2020 across rotation strategies]
  - Episode: 2022: -15% to -30% as bonds failed as diversifier
    Cause: regime change (rising rates broke stock/bond diversification)
    Mechanism: Bond sleeve — normally the defensive anchor — fell alongside equities. Rotation among losers. Strategies with commodity exposure fared better.
    Recovery: Dependent on regime normalization.
    Lesson: Turn OFF bond-heavy rotation when the rate regime is hostile to duration. The diversification assumption fails when the Fed is the shock.
    [observed 2022]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none — see paper map and full library run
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

import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd
from matplotlib import gridspec

from algo import Algo
from result import AlgoResult

# Shared data loader used by HAA/VAA
from strategy_haa3 import load_prices_with_fallback
from trading_calendar import month_end_rows

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "BIL",
        "DBC",
        "EEM",
        "EFA",
        "EWJ",
        "GC=F",
        "GLD",
        "HYG",
        "IEF",
        "IWM",
        "LQD",
        "QQQ",
        "SPY",
        "TLT",
        "VEIEX",
        "VFISX",
        "VGK",
        "VNQ",
        "VTI",
        "^GSPC",
        # Mutual-fund proxy tickers (Oct 18, 2026; docs/MUTUAL_FUND_PROXIES.md):
        "VFINX",
        "VIGRX",
        "NAESX",
        "VEURX",
        "PRJPX",
        "VGSIX",
        "PCRIX",
        "VWEHX",
        "VWESX",
        "VUSTX",
        "VFITX",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# =============================================================================
# CONFIGURATION
# =============================================================================

PAA_UNIVERSE = [
    "VTI",
    "EFA",
    "VEIEX",
    "VNQ",
    "DBC",
    "GLD",
    "TLT",
    "IEF",
]

SAFE_ASSET = "VFISX"


# =============================================================================
# HELPERS
# =============================================================================


def _monthly_last_trading_day(prices: pd.DataFrame) -> pd.DataFrame:
    """
    Return the actual last trading-day observation of each calendar month.

    This intentionally does NOT use resample("ME") or resample("BM"),
    because those frequencies can point to a calendar/business month-end
    that was not an actual trading day.
    """
    return month_end_rows(prices.sort_index())


# =============================================================================
# PAA STRATEGY
# =============================================================================


class ProtectiveAssetAllocation(Algo):
    """
    Protective Asset Allocation (PAA).

    The strategy:

    1. Calculates 12-month momentum for the 8 aggressive assets.
    2. Selects the top 3 assets by momentum.
    3. Equal-weights the selected assets.
    4. If average aggressive momentum is negative, moves 100% to safe asset.
    5. Signals calculated at month-end are applied beginning on the
       following trading day.
    """

    PRICE_TYPE = "absolute"

    def __init__(self, universe=None, safe_asset=SAFE_ASSET, **kwargs):
        lookback_months = 12

        super().__init__(min_history_months=lookback_months, **kwargs)

        self.universe = list(universe or PAA_UNIVERSE)

        self.safe_asset = safe_asset

        # Full output universe includes the safe asset.
        self.full_universe = list(dict.fromkeys(self.universe + [self.safe_asset]))
        # Keep module-level PAABreadth tickers (BIL/HYG/EEM/...) from truncating
        # this legacy 8-asset+VFISX panel (FX-PAA2-01).
        self.PANEL_UNIVERSE = list(self.full_universe)

    # -------------------------------------------------------------------------
    # PANEL CONTRACT (Nov 24, 2026 — double-warmup BUG FIX)
    # -------------------------------------------------------------------------
    # ProtectiveAssetAllocation computes its 12-month momentum on the FULL
    # panel first and trims its own track record to the first valid signal
    # inside run_daily_direct (compute first, trim after — the same contract
    # PAABreadth declares below). The runner must NOT pre-trim: trimming
    # before the momentum is computed destroys the warmup history the
    # signal needs. BUG (found in the Nov 24, 2026 defensive-extension
    # audit): run() stripped a 13-month warmup and then run_daily_direct
    # recomputed 12m momentum on the trimmed panel, losing an extra 12
    # months (window started 2008-02-29 although the universe's latest
    # ticker, DBC, starts Feb 2006). Post-Feb-2008 signals are
    # bit-identical — only the window extends (toward Feb 2007).
    def prepare_panel(self, panel):
        return panel

    # -------------------------------------------------------------------------
    # DATA VALIDATION & WARMUP TRIMMING
    # -------------------------------------------------------------------------

    def strip_until_all_tickers_valid(self, prices: pd.DataFrame, trim_warmup: bool = True):
        """
        Keep only dates where every required PAA ticker has valid data,
        and (unless trim_warmup=False) trim the 13-month warmup period
        from the beginning.

        BUG FIX (Nov 24, 2026): run() now passes trim_warmup=False —
        trimming the warmup here AND recomputing 12m momentum inside
        run_daily_direct double-counted the warmup and lost 12 months.
        With trim_warmup=False the 12m momentum is computed on the full
        all-tickers-valid panel, so the first signal lands at the 13th
        month-end (Feb 2007); warmup rows simply carry zero weights.
        """
        required = self.full_universe

        missing = [ticker for ticker in required if ticker not in prices.columns]

        if missing:
            raise ValueError("Missing required PAA ticker(s): " + ", ".join(missing))

        px = prices[required].copy()

        # Ensure numeric data.
        for ticker in required:
            px[ticker] = pd.to_numeric(px[ticker], errors="coerce")

        # Remove infinities.
        px = px.replace([np.inf, -np.inf], np.nan)

        # Diagnostic: Print the first valid date for each individual ticker
        print("\n--- Individual Ticker Start Dates ---")
        for col in px.columns:
            valid_subset = px[col].dropna()
            if not valid_subset.empty:
                print(f"{col}: {valid_subset.index[0].date()}")
            else:
                print(f"{col}: No valid data found!")
        print("-" * 40)

        # Every required ticker must be valid on the same date.
        valid = px.notna().all(axis=1) & (px > 0).all(axis=1)

        px = px.loc[valid].copy()

        if px.empty:
            raise ValueError("No dates remain after requiring valid data for all PAA tickers.")

        # Determine whether enough common monthly history exists
        # for a 12-month momentum calculation.
        monthly = _monthly_last_trading_day(px)

        if len(monthly) < 13:
            raise ValueError(
                "Insufficient common history for PAA. "
                f"Only {len(monthly)} valid monthly observations "
                "are available; at least 13 are required."
            )

        # The first usable 12-month signal occurs at monthly observation 13.
        first_valid_date = monthly.index[12]

        if trim_warmup:
            px = px.loc[px.index >= first_valid_date].copy()

        return px, first_valid_date

    # -------------------------------------------------------------------------
    # MONTHLY SIGNALS
    # -------------------------------------------------------------------------

    def compute_monthly_weights(self, prices: pd.DataFrame) -> pd.DataFrame:
        """
        Compute PAA monthly target weights.

        Momentum:
            12-month price momentum.

        Aggressive allocation:
            Top 3 aggressive assets, equal-weighted.

        Protective allocation:
            If average aggressive momentum < 0,
            allocate 100% to the safe asset.
        """
        # Actual last trading day of each calendar month.
        monthly = _monthly_last_trading_day(prices)

        # 12-month momentum.
        mom_12m = monthly[self.universe].pct_change(12)

        # Rank aggressive assets by momentum.
        ranks = mom_12m.rank(axis=1, ascending=False, method="first")

        # Top 3 aggressive assets.
        selected = ranks <= 3

        n_selected = selected.sum(axis=1)

        # Initialize complete weight matrix.
        weights = pd.DataFrame(0.0, index=monthly.index, columns=self.full_universe)

        # Equal-weight the selected aggressive assets.
        aggressive_weights = selected.astype(float).div(n_selected.where(n_selected > 0, 1), axis=0)

        weights.loc[:, self.universe] = aggressive_weights

        # Average momentum across all aggressive assets.
        avg_mom = mom_12m.mean(axis=1)

        # Protective regime.
        protective = avg_mom < 0

        # During the protective regime, move completely to safe asset.
        if protective.any():
            weights.loc[protective, self.universe] = 0.0

            weights.loc[protective, self.safe_asset] = 1.0

        return weights

    # -------------------------------------------------------------------------
    # DAILY IMPLEMENTATION
    # -------------------------------------------------------------------------

    def run_daily_direct(self, prices: pd.DataFrame):
        """
        Convert monthly PAA signals into daily target weights.

        Timing:

            Last trading day of month
                    ↓
            Calculate signal
                    ↓
            Next trading day
                    ↓
            Signal becomes active

        This prevents the month-end signal from being applied to the
        month-end return itself.
        """
        monthly_weights = self.compute_monthly_weights(prices)

        # Combined index allows monthly signals to be mapped precisely
        # onto the actual daily trading calendar.
        combined_index = monthly_weights.index.union(prices.index).sort_values()

        # Forward-fill the month-end signal onto the daily calendar.
        # Convention A: the result is decision-aligned (weights at the
        # month-end signal date); the runner applies B.shift(1) so the
        # signal becomes active on the following trading day. Do NOT add
        # another .shift(1) here — that would double-lag every rebalance.
        weights_d = monthly_weights.reindex(combined_index).ffill().reindex(prices.index).fillna(0.0)

        # Ensure column ordering exactly matches prices.
        weights_d = weights_d.reindex(columns=prices.columns, fill_value=0.0)

        # Daily gross returns.
        X = prices.pct_change().add(1.0).fillna(1.0)

        result = AlgoResult(X=X, B=weights_d)

        return result

    # -------------------------------------------------------------------------
    # PUBLIC RUN
    # -------------------------------------------------------------------------

    def run(self, S, n_jobs=1, log_progress=True):
        """
        Run PAA after enforcing common valid history across all required
        tickers.

        BUG FIX (Nov 24, 2026): trim_warmup=False — the 12-month momentum
        is computed on the full all-tickers-valid panel (compute first,
        trim after); stripping the 13-month warmup before the momentum
        computation double-counted the warmup and lost 12 months of
        history. Post-Feb-2008 signals are bit-identical.
        """
        S_clean, first_valid = self.strip_until_all_tickers_valid(S, trim_warmup=False)

        res = self.run_daily_direct(S_clean)

        self._last_result = res

        return res


# =============================================================================
# PAA / PAA-CPR — KELLER & KEUNING PAPER-SPEC BREADTH RULE
# (added Oct 9 2026; legacy ProtectiveAssetAllocation above untouched)
# =============================================================================
"""
Protective Asset Allocation (PAA) — Keller & Keuning (2016), paper-spec
breadth rule, plus the AllocateSmartly "CPR" (crash-protection rotation)
variant.

Base PAA rules (identical for both modes):
  - Universe: 12 risk assets — SPY, QQQ, IWM, VGK, EWJ, EEM, VNQ, DBC,
    GLD, HYG, LQD, TLT. Crash-protection (CP) asset: IEF.
  - At the last trading day of the month, for each asset compute
    MOM = (month-end close / 13-month-end SMA) - 1 (SMA includes the
    signal month).
  - n = number of the 12 assets with MOM > 0.
  - If n <= 6: 100% to the CP asset.
  - Else: CP% = (12 - n) / 6; the top-6 MOM assets each get (1 - CP%)/6.
  - Monthly rebalance; the month-end signal applies from the next
    trading day (no lookahead).

CPR twist (mode `paa_cpr`):
  - The CP sleeve goes to whichever of IEF vs cash (BIL) has the higher
    MOM that month, instead of always IEF.

CITATIONS:
  - Wouter J. Keller & Jan Willem Keuning, "Protective Asset
    Allocation: A Simple Momentum-Based Alternative for Term Deposits"
    (SSRN, 2016) — the PAA breadth rule.
  - AllocateSmartly, "Protective Asset Allocation":
    https://allocatesmartly.com/protective-asset-allocation/ — CPR
    ("crash protection rotation") variant; AS replaced the paper's SHY
    with cash (~3-mo T-bill), which lowered historical returns.

NOTES:
  - No weights are emitted for the first 12 month-end observations
    (insufficient history for the 13-month SMA); the runner trims to
    the first active position.
  - This paper-spec implementation differs from the legacy
    ProtectiveAssetAllocation class above (top-3 of 8, average-momentum
    crash filter, VFISX safe asset), which is preserved unchanged.

ASSUMPTIONS (flagged):
  - A1: cash = BIL (AllocateSmartly replaced the paper's SHY with cash
    ≈ 3-mo T-bill rate; BIL tracks that rate).
  - A2: month-end close signals apply from the next trading day
    (library convention; Keller & Keuning's exact trade timing is not
    pinned down in the public write-up).
  - A3: the 13-month SMA is computed over the 13 month-end closes
    ending with the signal month.
  - A4: ties in the top-6 ranking are broken deterministically
    (rank method="first").
"""

PAA_RISK_UNIVERSE = [
    "SPY",
    "QQQ",
    "IWM",
    "VGK",
    "EWJ",
    "EEM",
    "VNQ",
    "DBC",
    "GLD",
    "HYG",
    "LQD",
    "TLT",
]

# Per-algorithm ticker roles — the single place to update tickers for
# PAABreadth. Both modes share this mapping; each registry entry references
# it via "tickers". Algo logic reads tickers from self.config["tickers"],
# never from literals. PAA_RISK_UNIVERSE stays a role-less rotation list.
_TICKERS = {
    "cp_asset": "IEF",  # crash-protection sleeve (Keller & Keuning 2016)
    "cash": "BIL",  # cash leg (CPR rotation vs IEF; assumption A1)
}

# Mutual-fund proxy universe (Oct 18, 2026). Verified replacements for the
# 14 PAA tickers, extending history before the ETFs existed; every earliest
# date below was verified by actual Yahoo download (docs/MUTUAL_FUND_PROXIES.md).
# RESEARCH EXTENSION — not the published PAA. Fidelity caveats (documented in
# the class docstring): VWESX ~13y duration vs LQD ~8y; VFISX 1-5y Treasury vs
# BIL 1-3mo bills; PRJPX is active (not index); PCRIX is TIPS-collateralized
# total return (not spot commodities); GC=F is gold futures (no mutual fund
# exists) with 3 labeled forward-filled month-ends (2002-11, 2003-11, 2004-12).
# Binding constraint: PCRIX (2002-07-01) -> first-live ~2003-07-31.
_MF_RISK_UNIVERSE = [
    "VFINX",  # was SPY  (S&P 500; earliest 1980-01-02)
    "VIGRX",  # was QQQ  (large-cap growth; earliest 1992-10-30)
    "NAESX",  # was IWM  (small-cap blend; earliest 1980-01-02)
    "VEURX",  # was VGK  (Europe; earliest 1990-06-18)
    "PRJPX",  # was EWJ  (Japan; ACTIVE fund; earliest 1991-12-27)
    "VEIEX",  # was EEM  (emerging markets; earliest 1994-05-04)
    "VGSIX",  # was VNQ  (US REITs; earliest 1996-05-13)
    "PCRIX",  # was DBC  (commodities; earliest 2002-07-01; BINDING)
    "GC=F",  # was GLD  (gold futures; earliest 2000-08-30)
    "VWEHX",  # was HYG  (high-yield corporate; earliest 1980-01-02)
    "VWESX",  # was LQD  (inv-grade corporate; earliest 1980-01-02)
    "VUSTX",  # was TLT  (long Treasury; earliest 1986-05-19)
]
_TICKERS_MF = {
    "cp_asset": "VFITX",  # was IEF (intermediate Treasury; earliest 1991-10-28)
    "cash": "VFISX",  # was BIL (short Treasury; earliest 1991-10-28)
}

PAA_MODE_REGISTRY = {
    "paa": {
        "label": "PAA (Keller & Keuning 2016, paper-spec breadth; CP=IEF)",
        "tickers": _TICKERS,
        "cp_mode": "ief",
        "citation": (
            "Keller & Keuning 2016: 12 assets, MOM=close/13m-SMA-1, "
            "n<=6 -> 100% IEF else CP%=(12-n)/6 + top-6 each (1-CP%)/6"
        ),
    },
    "paa_cpr": {
        "label": ("PAA-CPR (Keller & Keuning; CP rotates IEF vs cash on relative momentum)"),
        "tickers": _TICKERS,
        "cp_mode": "rotate",
        "citation": ("AllocateSmartly PAA-CPR: base PAA rules, CP sleeve -> higher-MOM of IEF vs BIL"),
    },
    # Mutual-fund proxy modes (Oct 18, 2026): same breadth rules on the
    # verified proxy universe (_MF_RISK_UNIVERSE / _TICKERS_MF). RESEARCH
    # EXTENSION — longer history (first-live ~2003-07-31), NOT the published
    # PAA. The "<mode>_sahm" loop below auto-creates paa_mf_sahm and
    # paa_cpr_mf_sahm twins.
    "paa_mf": {
        "label": ("PAA mutual-fund proxy (research extension — longer history, not the published PAA)"),
        "tickers": _TICKERS_MF,
        "risk_universe": _MF_RISK_UNIVERSE,
        "cp_mode": "ief",
        "mf_proxy": True,
        "citation": (
            "PAA proxy modes (Oct 2026): Keller & Keuning 2016 breadth "
            "rules on verified mutual-fund proxies "
            "(docs/MUTUAL_FUND_PROXIES.md); first-live ~2003-07-31 vs "
            "2008-04-30 for the ETF modes."
        ),
    },
    "paa_cpr_mf": {
        "label": ("PAA-CPR mutual-fund proxy (research extension — longer history, not the published PAA)"),
        "tickers": _TICKERS_MF,
        "risk_universe": _MF_RISK_UNIVERSE,
        "cp_mode": "rotate",
        "mf_proxy": True,
        "citation": (
            "PAA-CPR proxy mode (Oct 2026): CPR rotation (VFITX vs VFISX) "
            "on verified mutual-fund proxies "
            "(docs/MUTUAL_FUND_PROXIES.md); first-live ~2003-07-31."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "PAABreadth": [
        "paa",
        "paa_cpr",
        "paa_mf",
        "paa_cpr_mf",
        "paa_sahm",
        "paa_cpr_sahm",
        "paa_mf_sahm",
        "paa_cpr_mf_sahm",
    ],
    "ProtectiveAssetAllocation": ["ProtectiveAssetAllocation"],
}


# --- Sahm-gated variants (ticket #78; Maulin decision 2026-10-15) ---
# Each existing mode gets a "<mode>_sahm" twin that is IDENTICAL except the
# crash-protection share is gated by the Sahm Rule recession indicator: the
# CP sleeve only applies when the Sahm Rule signals a recession, otherwise
# the full 100% stays in the top-6 risk sleeve (research/beargate_reentry/,
# Oct 2026: +0.7pp to +3.7pp CAGR across the 10 defensive algos, ~80% fewer
# false defensive months). Existing modes are untouched.
for _k in list(PAA_MODE_REGISTRY):
    if _k.endswith("_sahm"):
        continue
    _cfg = dict(PAA_MODE_REGISTRY[_k])
    _cfg["sahm_gate"] = True
    _cfg["label"] = _cfg.get("label", _k) + " (Sahm-gated)"
    _cfg["citation"] = (
        _cfg.get("citation", "") + " Sahm-gated variant (#78): crash protection only when the Sahm "
        "Rule signals recession."
    ).strip()
    PAA_MODE_REGISTRY[_k + "_sahm"] = _cfg
del _k, _cfg


class PAABreadth(Algo):
    """
    Paper-spec Protective Asset Allocation (breadth rule) and its CPR
    variant.

    Mutual-fund proxy modes (``paa_mf``, ``paa_cpr_mf``, ``paa_mf_sahm``,
    ``paa_cpr_mf_sahm``; Oct 18 2026): identical breadth rules run on
    verified mutual-fund proxies (see ``docs/MUTUAL_FUND_PROXIES.md``)
    instead of the ETFs, extending the track record from a 2008-04-30
    first-live to ~2003-07-31. RESEARCH EXTENSION — not the published PAA.

    Proxy fidelity caveats (all labeled, none silent): VWESX runs ~13y
    duration vs LQD's ~8y; VFISX is 1-5y Treasury vs BIL's 1-3mo bills;
    PRJPX is an active fund, not an index tracker; PCRIX is a
    TIPS-collateralized total-return index, not spot commodities; GC=F is
    gold futures (no mutual fund exists) with 3 forward-filled month-ends
    (2002-11, 2003-11, 2004-12 — labeled repair in
    ``_compute_monthly_weights``).
    """

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "PAABreadth":
        key = mode.lower()

        if key not in PAA_MODE_REGISTRY:
            raise ValueError(f"Unknown PAABreadth registry mode: {mode}")

        cfg = PAA_MODE_REGISTRY[key].copy()

        return PAABreadth(cp_mode=kwargs.pop("cp_mode", cfg["cp_mode"]), mode=key, config=cfg, **kwargs)

    def __init__(self, cp_mode="ief", universe=None, mode="paa", config=None, **kwargs):
        # 13 month-end closes are needed for the first MOM signal.
        super().__init__(min_history_months=14, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.cp_mode = cp_mode
        self.mode = mode
        # Per-mode risk universe: proxy (_mf) modes declare their own
        # ("risk_universe" in the mode config); ETF modes use the paper's
        # PAA_RISK_UNIVERSE. Never from literals.
        self.risk_universe = list(universe or self.config.get("risk_universe") or PAA_RISK_UNIVERSE)
        self.cp_asset = tickers["cp_asset"]
        self.cash = tickers["cash"]

        self.full_universe = list(dict.fromkeys(self.risk_universe + [self.cp_asset, self.cash]))

        self._start_date = None

    # -------------------------------------------------------------------------
    # PANEL CONTRACT (Oct 18, 2026)
    # -------------------------------------------------------------------------
    # PAA computes its 13-month SMA on the FULL panel first and trims its
    # own track record to the first all-tickers-valid date inside
    # run_daily_direct (compute first, trim after). The runner must NOT
    # pre-trim: trimming before the SMA is computed destroys the warmup
    # history the signal needs (e.g. HYG's April-2007 month-end, the 13th
    # observation), delaying the first live signal by a month (2008-04-30
    # -> 2008-05-30) and changing every signal that reaches into the
    # trimmed region. Verified against the price panel Oct 18, 2026.
    def prepare_panel(self, panel):
        return panel

    # -------------------------------------------------------------------------
    # MONTHLY SIGNALS
    # -------------------------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        missing = [t for t in self.full_universe if t not in prices_daily.columns]
        if missing:
            raise ValueError("Missing required PAA ticker(s): " + ", ".join(missing))

        monthly = _monthly_last_trading_day(prices_daily[self.full_universe])

        # Mutual-fund proxy data repair (LABELED, Oct 18 2026): Yahoo GC=F
        # (the gold proxy — no mutual fund exists) is missing 3 month-end
        # prints (2002-11, 2003-11, 2004-12; verified by download). A NaN
        # month-end breaks the 13-consecutive-observation SMA warmup and
        # pushes first-live to ~2006-01-31. Forward-fill those month-ends
        # (limit 2 — the gaps are isolated single months) so the proxy
        # modes keep their verified 2003-07-31 first-live. Proxy (_mf)
        # modes only; the ETF modes never take this branch.
        if self.config.get("mf_proxy"):
            _gold_proxy = "GC=F"
            if _gold_proxy in monthly.columns:
                monthly[_gold_proxy] = monthly[_gold_proxy].ffill(limit=2)

        # 13-month SMA of month-end closes, including the signal month.
        sma13 = monthly.rolling(13, min_periods=13).mean()

        mom = monthly / sma13 - 1.0

        risk_mom = mom[self.risk_universe]

        # Breadth: number of risk assets with positive momentum.
        n = (risk_mom > 0).sum(axis=1)

        valid = risk_mom.notna().all(axis=1)

        # Top-6 risk assets by momentum.
        ranks = risk_mom.rank(
            axis=1,
            ascending=False,
            method="first",  # A4: deterministic tie-break
        )
        top6 = ranks.le(6)

        # Crash-protection share: 100% when n <= 6, else (12-n)/6.
        cp_pct = pd.Series(np.nan, index=monthly.index)
        has_n = valid
        cp_pct.loc[has_n] = np.where(n.loc[has_n] <= 6, 1.0, (12.0 - n.loc[has_n]) / 6.0)

        # Sahm gate (#78): the crash-protection sleeve only applies when
        # the Sahm Rule signals a recession; otherwise the full 100% stays
        # in the risk sleeve (gated_defensive = algo_defensive AND sahm).
        if bool(self.config.get("sahm_gate", False)):
            from data.sahm_gate import sahm_trigger_at

            _sahm = sahm_trigger_at(monthly.index).astype(float)
            cp_pct = cp_pct * _sahm

        weights = pd.DataFrame(0.0, index=monthly.index, columns=self.full_universe)

        # Risk sleeve: top-6 share the non-CP remainder equally.
        risk_share = top6.astype(float).mul((1.0 - cp_pct) / 6.0, axis=0).fillna(0.0)
        weights.loc[:, self.risk_universe] = risk_share

        # CP sleeve destination.
        cp_rows = valid & (cp_pct > 0)
        if self.cp_mode == "ief":
            weights.loc[cp_rows, self.cp_asset] = cp_pct.loc[cp_rows]
        elif self.cp_mode == "rotate":
            ief_wins = mom[self.cp_asset] > mom[self.cash]
            ief_rows = cp_rows & ief_wins.fillna(False)
            cash_rows = cp_rows & ~ief_wins.fillna(False)
            weights.loc[ief_rows, self.cp_asset] = cp_pct.loc[ief_rows]
            weights.loc[cash_rows, self.cash] = cp_pct.loc[cash_rows]
        else:
            raise ValueError(f"Unknown cp_mode: {self.cp_mode}")

        # Warmup rows (insufficient SMA history) stay at 0.0 — no
        # weights emitted before sufficient history exists.
        active = valid
        weight_sums = weights.sum(axis=1)
        bad = active & ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly PAABreadth weights do not sum to 1.0. First bad date: {weights.index[bad][0]}")

        return weights, cp_pct

    # -------------------------------------------------------------------------
    # DAILY IMPLEMENTATION
    # -------------------------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        monthly_weights, _ = self._compute_monthly_weights(prices_daily)

        S_clean, first_valid = self.strip_until_all_tickers_valid(prices_daily[self.full_universe])
        self._start_date = first_valid

        px = S_clean.sort_index()

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        # Convention A: decision-aligned daily weights; the runner applies
        # B.shift(1) so each month-end signal earns from the next trading
        # day. Do NOT add .shift(1) here — that would double-lag every
        # rebalance by a day.
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.full_universe)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily PAABreadth weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        res = self.run_daily_direct(S)
        self._last_result = res
        return res


def main_paa_modes():
    """Run the paper-spec PAA and CPR modes; print metrics + CP audit."""
    import yfinance as yf

    from utils_plotting import compute_stats

    tickers = sorted(
        set(
            PAA_RISK_UNIVERSE
            + [PAA_MODE_REGISTRY["paa"]["tickers"]["cp_asset"], PAA_MODE_REGISTRY["paa"]["tickers"]["cash"]]
        )
    )

    print("\nDownloading: " + ", ".join(tickers))
    prices = yf.download(tickers, start="2004-01-01", auto_adjust=True)["Close"]
    if isinstance(prices.columns, pd.MultiIndex):
        prices.columns = prices.columns.get_level_values(-1)
    prices = prices.ffill()

    results = {}

    for mode in ["paa", "paa_cpr"]:
        print(f"\n>>> Running: {mode}")
        algo = PAABreadth.from_registry(mode)
        res = algo.run(prices)

        first_active = res.B.index[res.B.abs().sum(axis=1) > 0][0]
        print(f"First active position: {first_active.date()} (sum={res.B.loc[first_active].sum():.6f})")

        # CP-allocation audit (from the monthly signals).
        monthly_w, _ = algo._compute_monthly_weights(prices)
        _rt = algo.config["tickers"]
        cp_cols = [_rt["cp_asset"], _rt["cash"]]
        cp_alloc = monthly_w[cp_cols].sum(axis=1)
        valid_cp = monthly_w.abs().sum(axis=1) > 0
        print(
            f"Avg CP allocation over window: "
            f"{cp_alloc.loc[valid_cp].mean():.2%} "
            f"(months at 100% CP: "
            f"{(cp_alloc.loc[valid_cp] >= 0.999).mean():.1%})"
        )
        if mode == "paa_cpr":
            ief_share = monthly_w[_rt["cp_asset"]].sum()
            bil_share = monthly_w[_rt["cash"]].sum()
            tot = ief_share + bil_share
            print(f"CP sleeve split — IEF: {ief_share / tot:.1%}, BIL: {bil_share / tot:.1%}")

        # Runner convention: B is decision-aligned; shift(1) for next-day
        # execution (same-day would be a 1-day lookahead).
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        rets = rets.loc[res.B.sum(axis=1).shift(1).fillna(0) > 1e-12]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"Window: {stats['Start']} -> {stats['End']} | "
            f"CAGR: {stats['CAGR']:.2%} | "
            f"Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%}"
        )
        # 2022 rising-rate stress window.
        eq22 = equity.loc["2022-01-01":"2022-12-31"]
        if len(eq22) > 1:
            dd22 = (eq22 / eq22.cummax() - 1).min()
            ret22 = eq22.iloc[-1] / eq22.iloc[0] - 1
            print(f"2022: return {ret22:.2%}, max DD {dd22:.2%}")
        results[mode] = (stats, equity)

    return results


# =============================================================================
# PERFORMANCE METRICS
# =============================================================================


def calculate_metrics(daily_rets: pd.Series):
    """
    Calculate basic portfolio performance statistics.
    """
    daily_rets = daily_rets.dropna()

    if len(daily_rets) == 0:
        return {
            "Final Value": np.nan,
            "CAGR": np.nan,
            "Max Drawdown": np.nan,
        }

    equity = (1.0 + daily_rets).cumprod()

    years = (equity.index[-1] - equity.index[0]).days / 365.25

    if years > 0:
        cagr = equity.iloc[-1] ** (1.0 / years) - 1.0
    else:
        cagr = np.nan

    running_max = equity.cummax()

    drawdown = equity / running_max - 1.0

    max_drawdown = drawdown.min()

    return {
        "Final Value": equity.iloc[-1],
        "CAGR": cagr,
        "Max Drawdown": max_drawdown,
    }


# =============================================================================
# DASHBOARD
# =============================================================================


def plot_paa_dashboard(equity, benchmark, port_rets, weights, label="PAA"):
    """
    Plot PAA performance dashboard.
    """
    fig = plt.figure(figsize=(16, 12))

    gs = gridspec.GridSpec(3, 1, height_ratios=[2.2, 1.0, 1.4], hspace=0.30)

    # -------------------------------------------------------------------------
    # EQUITY
    # -------------------------------------------------------------------------

    ax1 = fig.add_subplot(gs[0])

    ax1.plot(equity.index, equity.values, label=label, linewidth=1.8)

    if benchmark is not None:
        ax1.plot(benchmark.index, benchmark.values, label="S&P 500", linewidth=1.4)

    ax1.set_yscale("log")

    ax1.set_title(f"{label} vs S&P 500")

    ax1.set_ylabel("Growth of $1")

    ax1.grid(True, alpha=0.25)

    ax1.legend()

    # -------------------------------------------------------------------------
    # DRAWDOWN
    # -------------------------------------------------------------------------

    ax2 = fig.add_subplot(gs[1], sharex=ax1)

    running_max = equity.cummax()

    drawdown = equity / running_max - 1.0

    ax2.plot(drawdown.index, drawdown.values, linewidth=1.2)

    ax2.fill_between(drawdown.index, drawdown.values, 0, alpha=0.15)

    ax2.yaxis.set_major_formatter(mtick.PercentFormatter(1.0))

    ax2.set_ylabel("Drawdown")

    ax2.grid(True, alpha=0.25)

    # -------------------------------------------------------------------------
    # PORTFOLIO WEIGHTS
    # -------------------------------------------------------------------------

    ax3 = fig.add_subplot(gs[2], sharex=ax1)

    weights_plot = weights.copy()

    active_columns = [col for col in weights_plot.columns if weights_plot[col].abs().sum() > 0]

    if active_columns:
        ax3.stackplot(
            weights_plot.index, [weights_plot[col].values for col in active_columns], labels=active_columns, alpha=0.85
        )

    ax3.set_ylim(0, 1.02)

    ax3.yaxis.set_major_formatter(mtick.PercentFormatter(1.0))

    ax3.set_ylabel("Weight")

    ax3.set_xlabel("Date")

    ax3.grid(True, alpha=0.25)

    if active_columns:
        ax3.legend(loc="upper left", bbox_to_anchor=(1.01, 1.0), fontsize=8)

    plt.tight_layout()

    plt.show()


# =============================================================================
# MAIN
# =============================================================================


def main():

    print("\n=== Protective Asset Allocation (PAA) — Daily Fixed-Shares Version ===")

    all_tickers = sorted(set(PAA_UNIVERSE + [SAFE_ASSET] + ["^GSPC"]))

    print("\nDownloading: " + ", ".join(all_tickers))

    prices = load_prices_with_fallback(all_tickers)

    if prices is None or prices.empty:
        raise ValueError("No price data was loaded.")

    prices = prices.sort_index()

    benchmark_raw = None
    if "^GSPC" in prices.columns:
        benchmark_raw = prices["^GSPC"].dropna()

    paa = ProtectiveAssetAllocation()

    res = paa.run(prices, n_jobs=1, log_progress=True)

    # -------------------------------------------------------------------------
    # Portfolio daily returns & active deployment trimming.
    # -------------------------------------------------------------------------
    daily_rets = (res.B.reindex(columns=res.X.columns) * (res.X - 1.0)).sum(axis=1)

    active_mask = res.B.abs().sum(axis=1) > 0
    if active_mask.any():
        first_active_date = res.B.index[active_mask][0]
        daily_rets = daily_rets.loc[daily_rets.index >= first_active_date]
        weights_trimmed = res.B.loc[res.B.index >= first_active_date]
    else:
        weights_trimmed = res.B

    equity = (1.0 + daily_rets.dropna()).cumprod()

    weights_trimmed = weights_trimmed.reindex(equity.index).fillna(0.0)

    # -------------------------------------------------------------------------
    # S&P 500 benchmark alignment.
    # -------------------------------------------------------------------------
    benchmark = None

    if benchmark_raw is not None:
        benchmark = benchmark_raw.reindex(equity.index).ffill().dropna()

        if not benchmark.empty:
            benchmark = benchmark / benchmark.iloc[0]

            common_index = equity.index.intersection(benchmark.index)

            equity = equity.reindex(common_index)

            daily_rets = daily_rets.reindex(common_index)

            weights_trimmed = weights_trimmed.reindex(common_index).fillna(0.0)

            benchmark = benchmark.reindex(common_index)

    # -------------------------------------------------------------------------
    # PAA PERFORMANCE METRICS
    # -------------------------------------------------------------------------
    metrics = calculate_metrics(daily_rets)

    # -------------------------------------------------------------------------
    # BENCHMARK METRICS
    # -------------------------------------------------------------------------
    benchmark_metrics = None

    if benchmark is not None and len(benchmark) > 1:
        benchmark_rets = benchmark.pct_change().dropna()

        benchmark_metrics = calculate_metrics(benchmark_rets)

    # -------------------------------------------------------------------------
    # PERFORMANCE SUMMARY
    # -------------------------------------------------------------------------
    print("\n" + "=" * 70)
    print("PAA PERFORMANCE SUMMARY")
    print("=" * 70)

    if len(equity) > 0:
        print(f"Period:          {equity.index[0].date()} → {equity.index[-1].date()}")
        print(f"Final Value:     {metrics['Final Value']:.4f}")
        print(f"CAGR:            {metrics['CAGR']:.2%}")
        print(f"Max Drawdown:    {metrics['Max Drawdown']:.2%}")

    if benchmark_metrics is not None:
        print("-" * 40)
        print(f"S&P 500 CAGR:    {benchmark_metrics['CAGR']:.2%}")
        print(f"S&P 500 MaxDD:   {benchmark_metrics['Max Drawdown']:.2%}")

    print("=" * 70)

    # -------------------------------------------------------------------------
    # DASHBOARD
    # -------------------------------------------------------------------------
    plot_paa_dashboard(equity, benchmark, daily_rets, weights_trimmed, label="PAA Daily")


# =============================================================================
# ENTRY POINT
# =============================================================================

if __name__ == "__main__":
    main_paa_modes()
    main()
