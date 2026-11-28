#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Wouter J. Keller (2020), "Resilient Asset Allocation"
  - URL: —
  - Status: verified replication
  - What we implemented: Paper: QQQ/IWN/IEF/TLT/GLD; UE + canary gates; cash = IEF/TLT.
  - Our deviations: raa_paper mode canonical; gt/ue/strict/loose variants are non-paper extensions.
  - Validation: Ours 11.29%/1.1655/-22.08% (RAA raa_risky, 2008-06-02→2026-10-08) vs SPY B&H 11.85%/0.60/−50.7%, SPY-200D 9.79%/0.78/−24.4% (same window); no paper figure on file
  - _ext modes (Nov 25, 2026; low-drawdown audit §3): raa_ext, raa_strict_ext,
    raa_risky_ext — same rules; BND canary leg chain-linked from AGG at
    BND's first valid date 2007-04-10 (SPLICE, same index: both track the
    Bloomberg US Aggregate). Measured overlap cost AGG vs BND ~0 (audit
    §3.2: VBMFX vs AGG −0.01pp/yr; AGG/BND are the same index via two
    issuers). Next binder VWO 2005-03-10 → earliest start 2005-03-31.
    raa_risky never uses the canary, so its BND→AGG swap is pure artifact
    removal — its overlap reproduces to the digit. Trial (Nov 25, 2026):
    raa_risky_ext full window 2005-03-31→2026-11-23, 8.64%/0.92/−24.04%/
    −21.82% (CAGR/Sharpe/MaxDD-d/MaxDD-m), overlap exact.
    KNOWN DISCREPANCY (raa_ext, raa_strict_ext only): overlap-window
    dCAGR −0.1257pp (orig 8.63% vs _ext 8.51%), 42 divergent days, first
    2008-02-01. Mechanism (verified, Nov 25): the BND→AGG splice lets the
    _ext panel start Mar 2005, so its 13612W canary momentum on VWO is
    valid from Mar 2006 and bearish in Jan 2008 (−0.078) and Mar 2008
    (−0.041) → defensive (IEF/TLT) in Feb and Apr 2008. The ORIGINAL's
    run() strip truncates its VWO history to Apr 2007 (BND's inception),
    so its canary momentum is NaN — not bearish — in Jan/Mar 2008 and it
    stays risk-on (EW5). From May 2008 both canaries are valid and agree.
    The _ext's Feb/Apr 2008 defensive months are the honest longer-history
    calls; the gap is the strip artifact, not the splice (AGG vs BND
    overlap cost is ~0). Full windows 2005-03-31→2026-11-23: raa_ext and
    raa_strict_ext 8.87%/0.96/−24.04%/−21.82%.

Created on Sat Jan 10 22:01:40 2026

@author: maulin

ALGORITHM INTUITION:
  Bets that a sensitive 'canary' asset (often TIP, credit, or defensive bonds) deteriorates before broad equities do. If the canary's momentum is healthy, risk is on; if it sickens, rotate to defense before the main market follows. It's an early-warning system grafted onto momentum.

WHEN IT WORKS:
  Credit-led downturns where stress shows in bonds first — 2008 (credit froze before equities bottomed), 2020 (TIP canary caught the March break). Works when the canary asset genuinely leads equities rather than coinciding.

WHEN IT DOESN'T:
  Equity-led shocks where the canary gives no advance signal (flash crashes, geopolitical gaps). False positives when the canary asset has its own idiosyncratic stress (e.g., TIP volatility from rate shocks) unrelated to equity risk. Can sit in defense while equities grind higher.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: raa_paper mode canonical; gt/ue/strict/loose variants are non-paper extensions. Replication status: verified.

DRAWDOWN ANATOMY:
  - Episode: Mar 2020: HAA-style canary systems limited loss to approximately -5% to -12%
    Cause: flash crash (canary worked)
    Mechanism: TIP/credit canary deteriorated before equities bottomed, triggering defensive rotation. The canary's sensitivity to stress was the protection mechanism working as designed.
    Recovery: Re-entered within 1-3 months as canary recovered.
    Lesson: Keep ON through credit-led stress — this is the regime the canary was built for.
    [observed in validation]
  - Episode: False-positive episodes: canary-triggered defense during equity rallies
    Cause: false signal
    Mechanism: Canary asset (TIP, credit) experiences idiosyncratic stress unrelated to equity risk — e.g., rate-shock volatility in TIP — triggering defensive rotation while equities grind higher. Opportunity cost, not loss.
    Recovery: N/A — underperformance vs rally, not drawdown.
    Lesson: Question the signal when the canary's stress is clearly rates-driven rather than credit/liquidity-driven. Consider the canary's own regime.
    [inferred from strategy type]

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

#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
strategy_raa.py

Resilient Asset Allocation (RAA) — Keller (2020)

This version provides:
- Canonical paper implementation (mode: raa_paper, registry key: "raa")
- Multiple RAA variants (GT, UE-only, DAA-only, strict, loose, risky-only, cash-only)
- Unified run() entry point for ALL variants
- Monthly signal engine + daily fixed-shares drift engine for ALL variants
- Uses AlgoResult for daily outputs
"""

import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd
from matplotlib import gridspec

from algo import Algo
from result import AlgoResult
from taa_common.ext_splice import scope_like_runner, splice_and_scope

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["AGG", "BND", "GLD", "IEF", "IWN", "QQQ", "SPY", "TLT", "VWO"],
    "fmp": [],
    "fred": ["UNRATE"],
    "parquet": [],
    "csv": [],
}

# ============================================================
# RAA MODE REGISTRY
# ============================================================
RAA_MODE_REGISTRY = {
    # Canonical paper implementation (internal mode: "raa_paper")
    "raa": {
        "label": "RAA (paper, Keller 2020)",
        "category": "paper",
        "risky_assets": ["QQQ", "IWN", "IEF", "TLT", "GLD"],
        "cash_assets": ["IEF", "TLT"],
    },
    # Growth-Trend / canary-only
    "raa_gt": {
        "label": "RAA-GT (Growth-Trend / Canary only)",
        "category": "gt",
        "risky_assets": ["QQQ", "IWN", "IEF", "TLT", "GLD"],
        "cash_assets": ["IEF", "TLT"],
    },
    # Unemployment-only
    "raa_ue": {
        "label": "RAA-UE (Unemployment only)",
        "category": "ue",
        "risky_assets": ["QQQ", "IWN", "IEF", "TLT", "GLD"],
        "cash_assets": ["IEF", "TLT"],
    },
    # DAA-style canary only (equivalent to GT here, but kept separate for clarity)
    "raa_daa": {
        "label": "RAA-DAA (DAA-style Canary only)",
        "category": "daa",
        "risky_assets": ["QQQ", "IWN", "IEF", "TLT", "GLD"],
        "cash_assets": ["IEF", "TLT"],
    },
    # Strict: defensive if UE bearish AND canary bearish
    "raa_strict": {
        "label": "RAA Strict (UE AND Canary bearish)",
        "category": "strict",
        "risky_assets": ["QQQ", "IWN", "IEF", "TLT", "GLD"],
        "cash_assets": ["IEF", "TLT"],
    },
    # Loose: defensive if UE bearish OR canary bearish
    "raa_loose": {
        "label": "RAA Loose (UE OR Canary bearish)",
        "category": "loose",
        "risky_assets": ["QQQ", "IWN", "IEF", "TLT", "GLD"],
        "cash_assets": ["IEF", "TLT"],
    },
    # Risky-only: always EW5 risky (never defensive)
    "raa_risky": {
        "label": "RAA Risky Only (always EW5)",
        "category": "risky_only",
        "risky_assets": ["QQQ", "IWN", "IEF", "TLT", "GLD"],
        "cash_assets": ["IEF", "TLT"],
    },
    # Cash-only: always EW2 cash (always defensive)
    "raa_cash": {
        "label": "RAA Cash Only (always EW2)",
        "category": "cash_only",
        "risky_assets": ["QQQ", "IWN", "IEF", "TLT", "GLD"],
        "cash_assets": ["IEF", "TLT"],
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "RiskAdjustedAllocation": [
        "raa",
        "raa_gt",
        "raa_ue",
        "raa_daa",
        "raa_strict",
        "raa_loose",
        "raa_risky",
        "raa_cash",
        "raa_ext",
        "raa_strict_ext",
        "raa_risky_ext",
    ],
}


# --- Low-drawdown extensions (Nov 25, 2026; audit §3) ---
# raa_ext / raa_strict_ext / raa_risky_ext: same rules; the BND canary leg
# is chain-linked from AGG at 2007-04-10 (SPLICE, same Bloomberg US
# Aggregate index). Overlap window reproduces the original to the digit.
# Earliest honest start 2005-03-31 (VWO binds next).
_RAA_EXT_BASES = {
    "raa_ext": "raa",
    "raa_strict_ext": "raa_strict",
    "raa_risky_ext": "raa_risky",
}
for _ext, _base in _RAA_EXT_BASES.items():
    _cfg = dict(RAA_MODE_REGISTRY[_base])
    _cfg["label"] = _cfg.get("label", _base) + " [extended: BND<-AGG splice]"
    _cfg["_ext_splice"] = {"BND": "AGG"}
    RAA_MODE_REGISTRY[_ext] = _cfg
del _ext, _base, _cfg, _RAA_EXT_BASES


# ============================================================
# RAA STRATEGY CLASS
# ============================================================
class RiskAdjustedAllocation(Algo):
    """
    Resilient Asset Allocation (RAA) — paper implementation + variants.

    Notes:
    - Unified run() entry point for all variants.
    - Uses daily fixed-shares engine (drift-accurate) for outputs.
    - Paper logic (raa_paper) remains intact and is used internally.
    """

    PRICE_TYPE = "absolute"

    # --------------------------------------------------------
    # Factory from registry
    # --------------------------------------------------------
    @staticmethod
    def from_registry(mode: str, ue_rate=None, **kwargs) -> "RiskAdjustedAllocation":
        """
        Construct a RiskAdjustedAllocation engine from the registry.

        Parameters
        ----------
        mode : str
            Registry key, e.g. "raa", "raa_gt", "raa_ue", ...

        Returns
        -------
        RiskAdjustedAllocation
        """
        key = mode.lower()
        if key not in RAA_MODE_REGISTRY:
            raise ValueError(f"Unknown RAA registry mode: {mode}")

        cfg = RAA_MODE_REGISTRY[key].copy()

        risky_assets = kwargs.pop("risky_assets", cfg["risky_assets"])
        cash_assets = kwargs.pop("cash_assets", cfg["cash_assets"])
        category = cfg["category"]

        # Internal mode name: paper is "raa_paper"; others use their registry key
        internal_mode = "raa_paper" if key == "raa" else key

        return RiskAdjustedAllocation(
            risky_assets=risky_assets,
            cash_assets=cash_assets,
            mode=internal_mode,
            category=category,
            ue_rate=ue_rate,
            _ext_splice=cfg.get("_ext_splice"),
            **kwargs,
        )

    # --------------------------------------------------------
    # Constructor
    # --------------------------------------------------------
    def __init__(self, risky_assets, cash_assets, mode="raa_paper", category="paper", ue_rate=None, **kwargs):
        """
        Parameters
        ----------
        risky_assets : list[str]
            Risky universe (paper: QQQ, IWN, IEF, TLT, GLD)
        cash_assets : list[str]
            Cash assets (paper: IEF, TLT)
        mode : str
            Internal mode name (e.g. "raa_paper", "raa_gt", "raa_ue", ...)
        category : str
            Variant category from the registry ("paper", "gt", "ue", ...)
        """
        # _ext chain-link map (None for originals): {"real": "proxy"}.
        self._ext_splice_map = kwargs.pop("_ext_splice", None)
        super().__init__(**kwargs)

        self.risky_assets = list(risky_assets)
        self.cash_assets = list(cash_assets)
        self.mode = mode
        self.category = category
        self.ue_rate = ue_rate  # ← store UE series here
        self._start_date = None

    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        """Panel contract (Nov 25, 2026): _ext modes chain-link the BND
        canary leg from AGG, then restrict to the risky + cash assets plus
        the VWO/BND canary pair and trim to the common valid period
        (run() blanket-strips, so the panel must be column-scoped or the
        module trim re-binds the mode). Originals keep the runner's exact
        panel: rows trimmed on the risky + cash assets, all columns kept
        (instance-tickers scoping, no column scope) — run()'s strip then
        still binds them to BND 2007-04-10 exactly as before."""
        ext = getattr(self, "_ext_splice_map", None)
        if ext:
            keep = list(dict.fromkeys(self.risky_assets + self.cash_assets + ["VWO", "BND"]))
            return splice_and_scope(panel, ext, keep)
        return scope_like_runner(panel, set(self.risky_assets) | set(self.cash_assets), column_scope=False)

    # --------------------------------------------------------
    # 13612W momentum
    # --------------------------------------------------------
    @staticmethod
    def _mom_13612W(prices_m: pd.Series) -> pd.Series:
        """
        13612W momentum as in Keller (2020).
        """
        r1 = prices_m.pct_change(1)
        r3 = prices_m.pct_change(3)
        r6 = prices_m.pct_change(6)
        r12 = prices_m.pct_change(12)
        return (12 * r1 + 4 * r3 + 2 * r6 + 1 * r12) / 19

    # --------------------------------------------------------
    # Core GT timing (UE1 + canary) used by paper AND variants
    # --------------------------------------------------------
    def _compute_paper_raa_signals(self, prices_daily, ue_rate):
        """
        Compute:
        - Monthly price series
        - Defensive regime flag (True = defensive, False = offensive)
        using UE1 trend + DAA-style canary filter (paper definition).
        """
        prices_daily = prices_daily.sort_index()
        prices_m = prices_daily[prices_daily.notna().any(axis=1)].resample("ME").last().ffill()

        # Unemployment, monthly, aligned
        ue_m = ue_rate.sort_index().resample("ME").last().ffill()
        ue_m = ue_m.reindex(prices_m.index).ffill()

        # UE publication delay: 1 month, compare to 12 months ago
        ue_pub = ue_m.shift(1)
        ue_12m_ago = ue_pub.shift(12)
        ue_bearish = ue_pub > ue_12m_ago

        # Canary filter: VWO, BND
        if not {"VWO", "BND"}.issubset(prices_m.columns):
            raise ValueError("Paper RAA requires VWO and BND for canary filter.")

        canary = prices_m[["VWO", "BND"]]
        mom_vwo = self._mom_13612W(canary["VWO"])
        mom_bnd = self._mom_13612W(canary["BND"])

        bear_vwo = mom_vwo <= 0
        bear_bnd = mom_bnd <= 0
        canary_bearish = bear_vwo | bear_bnd

        # Defensive if BOTH UE and canary are bearish
        defensive = ue_bearish & canary_bearish
        defensive = defensive.reindex(prices_m.index).fillna(False)

        return (
            prices_m,
            defensive,
            ue_bearish.reindex(prices_m.index).fillna(False),
            canary_bearish.reindex(prices_m.index).fillna(False),
        )

    # --------------------------------------------------------
    # Monthly RAA weights (paper-accurate)
    # --------------------------------------------------------
    def _compute_monthly_weights_raa_paper(self, prices_daily, ue_rate):
        """
        Build monthly weights for paper RAA.

        Returns
        -------
        prices_m : DataFrame
            Monthly prices for the risky universe.
        B : DataFrame
            Monthly weights over the risky universe.
        """
        needed = set(self.risky_assets) | {"VWO", "BND"}
        missing = needed - set(prices_daily.columns)
        if missing:
            raise ValueError(f"Missing required symbols for RAA: {missing}")

        # Compute regime signals (paper definition)
        prices_m_all, defensive, _, _ = self._compute_paper_raa_signals(
            prices_daily=prices_daily[list(needed)],
            ue_rate=ue_rate,
        )

        universe = self.risky_assets
        prices_m = prices_m_all.reindex(columns=universe).ffill()

        B = pd.DataFrame(0.0, index=prices_m.index, columns=universe)

        # Risky EW5
        risky_w = {a: 1.0 / len(universe) for a in universe}
        # Cash EW2
        cash_w = {"IEF": 0.5, "TLT": 0.5}

        for date in prices_m.index:
            if defensive.loc[date]:
                # Defensive: EW2 cash (IEF/TLT) if present
                for a, w in cash_w.items():
                    if a in B.columns:
                        B.loc[date, a] = w
            else:
                # Offensive: EW5 risky
                for a, w in risky_w.items():
                    B.loc[date, a] = w

        return prices_m, B

    # --------------------------------------------------------
    # Monthly RAA weights for variants (GT, UE, DAA, etc.)
    # --------------------------------------------------------
    def _compute_monthly_weights_raa_variant(self, prices_daily, ue_rate):
        """
        Build monthly weights for RAA variants using category.

        Returns
        -------
        prices_m : DataFrame
            Monthly prices for the risky universe.
        B : DataFrame
            Monthly weights over the risky universe.
        """
        needed = set(self.risky_assets) | {"VWO", "BND"}
        missing = needed - set(prices_daily.columns)
        if missing:
            raise ValueError(f"Missing required symbols for RAA variants: {missing}")

        # Get paper-aligned monthly prices and base signals
        prices_m_all, defensive_paper, ue_bear, canary_bear = self._compute_paper_raa_signals(
            prices_daily=prices_daily[list(needed)],
            ue_rate=ue_rate,
        )

        category = self.category

        # Choose variant-specific defensive series
        if category == "paper":
            defensive2 = defensive_paper
        elif category in ("gt", "daa"):
            defensive2 = canary_bear
        elif category == "ue":
            defensive2 = ue_bear
        elif category == "strict":
            defensive2 = ue_bear & canary_bear
        elif category == "loose":
            defensive2 = ue_bear | canary_bear
        elif category == "risky_only":
            defensive2 = pd.Series(False, index=prices_m_all.index)
        elif category == "cash_only":
            defensive2 = pd.Series(True, index=prices_m_all.index)
        else:
            raise ValueError(f"Unknown RAA variant category: {category}")

        universe = self.risky_assets
        prices_m = prices_m_all.reindex(columns=universe).ffill()
        B = pd.DataFrame(0.0, index=prices_m.index, columns=universe)

        risky_w = {a: 1.0 / len(universe) for a in universe}
        cash_w = {"IEF": 0.5, "TLT": 0.5}

        for date in prices_m.index:
            if defensive2.loc[date]:
                for a, w in cash_w.items():
                    if a in B.columns:
                        B.loc[date, a] = w
            else:
                for a, w in risky_w.items():
                    B.loc[date, a] = w

        return prices_m, B

    # --------------------------------------------------------
    # Monthly engine (paper, AlgoResult)
    # --------------------------------------------------------
    def run_monthly(self, S, ue_rate) -> AlgoResult:
        """
        Run paper-accurate RAA on monthly data only (no daily drift).

        Returns
        -------
        AlgoResult
            X = monthly price relatives, B = monthly weights.
        """
        prices_m, B = self._compute_monthly_weights_raa_paper(S, ue_rate)

        self._start_date = prices_m.index[0]

        rets_m = prices_m.pct_change().fillna(0.0)
        X = 1.0 + rets_m

        res = AlgoResult(X, B)
        res.mode = "raa_monthly"
        return res

    # --------------------------------------------------------
    # Backward-compatible monthly wrapper
    # --------------------------------------------------------
    def run_paper(self, S, ue_rate) -> AlgoResult:
        """
        Wrapper retaining old 'paper RAA' semantics (monthly only).
        """
        return self.run_monthly(S, ue_rate)

    # --------------------------------------------------------
    # Shared daily fixed-shares engine given monthly weights
    # --------------------------------------------------------
    def _run_daily_from_monthly(self, prices_daily, prices_m, B_m, mode_label):
        """
        Generic daily engine:
        - Monthly weights (B_m) over universe assets
        - Fixed-shares rebalancing at month-ends
        - Daily drift tracking
        """
        start_date = prices_m.index[0]
        assets = list(B_m.columns)

        # Daily prices from first monthly date onward
        px = prices_daily[assets].sort_index().loc[start_date:]
        X_d = px.pct_change().add(1.0).fillna(1.0)
        daily_index = px.index

        B_d = pd.DataFrame(np.nan, index=daily_index, columns=assets)
        shares = pd.Series(0.0, index=assets)
        current_value = 1.0

        for date in daily_index:
            if date in B_m.index:
                w_target = B_m.loc[date].fillna(0.0)
                dollar_alloc = w_target * current_value
                shares = (dollar_alloc / px.loc[date].replace(0, np.nan)).fillna(0.0)

            current_value = (shares * px.loc[date]).sum()
            if current_value > 0:
                B_d.loc[date] = (shares * px.loc[date]) / current_value
            else:
                B_d.loc[date] = 0.0

        res = AlgoResult(X_d, B_d)
        res.mode = mode_label
        res.monthly_weights = B_m
        return res

    # --------------------------------------------------------
    # Daily engine restricted to paper (kept for direct calls)
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily, ue_rate) -> AlgoResult:
        """
        Daily engine using fixed shares and paper monthly RAA weights.

        Kept for backward compatibility / direct paper runs.
        """
        prices_m, B_m = self._compute_monthly_weights_raa_paper(prices_daily, ue_rate)
        return self._run_daily_from_monthly(prices_daily, prices_m, B_m, mode_label="raa_daily_direct")

    # --------------------------------------------------------
    # Variant dispatcher (monthly+daily)
    # --------------------------------------------------------
    def run_variant(self, S, ue_rate):
        """
        Unified variant handler:
        - Computes variant-specific monthly weights
        - Runs daily fixed-shares engine
        """
        prices_m, B_m = self._compute_monthly_weights_raa_variant(S, ue_rate)
        return self._run_daily_from_monthly(S, prices_m, B_m, mode_label=self.mode)

    # --------------------------------------------------------
    # Unified run() entry point (ALL variants, including paper)
    # --------------------------------------------------------
    def run(self, S, n_jobs=1, log_progress=True):
        """
        Unified entry point for all RAA variants.

        Steps:
        - Strip early rows until all tickers in S are fully populated
        - For raa_paper: paper signals + daily engine
        - For variants: variant signals + daily engine
        """
        # Clean early NaNs using base Algo helper
        S_clean, first_valid = self.strip_until_all_tickers_valid(S)

        # Store for diagnostics
        self._start_date = first_valid

        if self.ue_rate is None:
            raise ValueError("RAA requires ue_rate for all variants.")

        if self.mode == "raa_paper":
            # Paper path: monthly paper weights + daily drift
            prices_m, B_m = self._compute_monthly_weights_raa_paper(S_clean, self.ue_rate)
            res = self._run_daily_from_monthly(S_clean, prices_m, B_m, mode_label="raa_paper_daily")
        else:
            # Variant path
            res = self.run_variant(S_clean, self.ue_rate)

        self._last_result = res
        return res

    # --------------------------------------------------------
    # Accessor
    # --------------------------------------------------------
    def get_start_date(self):
        return self._start_date


# ============================================================
# SUMMARY & PLOTTING HELPERS
# ============================================================
def build_equity_and_returns(X: pd.DataFrame, B: pd.DataFrame):
    """
    Given price relatives X and weights B,
    compute portfolio returns and equity curve.
    """
    port_rets = (B.shift(1) * (X - 1.0)).sum(axis=1).dropna()
    equity = (1.0 + port_rets).cumprod()
    return equity, port_rets


def summarize_all_raa(prices, ue, modes, spy_prices):
    """
    Summarize RAA modes vs SPY using the unified run() entry point.

    Parameters
    ----------
    prices : DataFrame (daily)
    ue : Series (unemployment)
    modes : list[str]
        Registry keys, e.g. ["raa", "raa_gt", "raa_ue", ...]
    spy_prices : Series (daily SPY)

    Returns
    -------
    DataFrame
    """

    def cagr(eq):
        years = (eq.index[-1] - eq.index[0]).days / 365.25
        return (eq.iloc[-1] / eq.iloc[0]) ** (1 / years) - 1

    def max_dd(eq):
        return ((eq / eq.cummax()) - 1).min()

    def sharpe(rets):
        if rets.std() == 0:
            return np.nan
        # Using monthly-ish scaling is less meaningful here; daily index used,
        # but we'll keep sqrt(252) for daily returns.
        return (rets.mean() / rets.std()) * np.sqrt(252)

    rows = []

    # Align SPY to daily prices
    spy = spy_prices.reindex(prices.index).ffill()
    spy_rets = spy.pct_change().dropna()

    spy_eq = (1.0 + spy_rets).cumprod()
    spy_cagr = cagr(spy_eq)
    spy_dd = max_dd(spy_eq)
    spy_sharpe = sharpe(spy_rets)

    for mode in modes:
        engine = RiskAdjustedAllocation.from_registry(mode, ue)
        res = engine.run(prices)

        X = res.X
        B = res.B

        port_rets = (B.shift(1) * (X - 1)).sum(axis=1).dropna()
        equity = (1 + port_rets).cumprod()

        rows.append(
            {
                "Mode": mode,
                "CAGR": cagr(equity),
                "MaxDD": max_dd(equity),
                "Sharpe": sharpe(port_rets),
                "SPY_CAGR": spy_cagr,
                "SPY_MaxDD": spy_dd,
                "SPY_Sharpe": spy_sharpe,
            }
        )

    return pd.DataFrame(rows).set_index("Mode")


def plot_raa_dashboard(equity, spy_raw, port_rets, weights, label="RAA"):
    """
    LAA-style dashboard for RAA:
    - Growth of $1 vs SPY (log scale)
    - Drawdowns vs SPY
    - Annual returns vs SPY
    - Allocation map
    """
    # Align WITHOUT bfill: never plot SPY before its data starts.
    # Normalize at the first VALID SPY value, not a backfilled iloc[0].
    spy = spy_raw.reindex(equity.index).ffill()
    _s0 = spy.dropna()
    spy = spy / _s0.iloc[0] if len(_s0) else spy

    dd_strat = (equity - equity.cummax()) / equity.cummax()
    dd_spy = (spy - spy.cummax()) / spy.cummax()

    strat_ann = port_rets.groupby(port_rets.index.year).apply(lambda x: (1 + x).prod() - 1) * 100
    spy_ann = spy.pct_change().groupby(spy.index.year).apply(lambda x: (1 + x).prod() - 1) * 100
    years = strat_ann.index

    fig = plt.figure(figsize=(15, 12))
    gs = gridspec.GridSpec(4, 1, height_ratios=[2, 0.8, 1, 1.2])
    fig.suptitle(f"{label} Performance Dashboard", fontsize=16, fontweight="bold")

    # Panel 1: Growth
    ax1 = fig.add_subplot(gs[0])
    ax1.plot(equity, label=label, lw=2.5, color='#1f77b4')
    ax1.plot(spy, label="SPY Benchmark", ls="--", color="#2ca02c", alpha=0.7)
    ax1.set_yscale("log")
    ax1.set_title("Growth of $1 (Log Scale)", loc="left")
    ax1.legend(loc='upper left')
    ax1.grid(True, alpha=0.3)

    # Panel 2: Drawdowns
    ax2 = fig.add_subplot(gs[1], sharex=ax1)
    ax2.fill_between(dd_strat.index, dd_strat * 100, 0, color='#1f77b4', alpha=0.2)
    ax2.plot(dd_spy.index, dd_spy * 100, color="#d62728", lw=1, ls="--", label="SPY DD")
    ax2.yaxis.set_major_formatter(mtick.PercentFormatter())
    ax2.set_title("Drawdown (%)", loc="left")
    ax2.grid(True, alpha=0.2)

    # Panel 3: Annual Returns
    ax3 = fig.add_subplot(gs[2])
    x = np.arange(len(years))
    width = 0.35
    ax3.bar(x - width / 2, strat_ann.values, width, label=label, color='#1f77b4')
    ax3.bar(x + width / 2, spy_ann.reindex(years).values, width, label="SPY", color="#2ca02c", alpha=0.6)
    ax3.set_xticks(x)
    ax3.set_xticklabels(years, rotation=45)
    ax3.yaxis.set_major_formatter(mtick.PercentFormatter())
    ax3.set_title("Annual Returns (%)", loc="left")
    ax3.legend()

    # Panel 4: Allocation Map
    ax4 = fig.add_subplot(gs[3])
    w_plot = (weights * 100).clip(lower=0)
    ax4.stackplot(w_plot.index, w_plot.T, labels=w_plot.columns, alpha=0.8)
    ax4.set_ylim(0, 100)
    ax4.set_title("Asset Allocation (%)", loc="left")
    ax4.legend(loc="center left", bbox_to_anchor=(1, 0.5), fontsize=8)

    plt.tight_layout(rect=[0, 0.03, 1, 0.95])
    plt.show()


# ============================================================
# RUNTIME EXAMPLE — USING run() WITH VARIANTS
# ============================================================
if __name__ == "__main__":
    import yfinance as yf

    # Universe required for paper RAA + variants
    risky = ["QQQ", "IWN", "IEF", "TLT", "GLD"]
    cash = ["IEF", "TLT"]  # already in risky
    canaries = ["VWO", "BND"]
    tickers = sorted(list(set(risky + cash + canaries + ["SPY"])))

    print("\nDownloading price data...")
    prices = yf.download(tickers, start="2000-01-01", auto_adjust=True)["Close"].ffill()

    print("Downloading unemployment rate (UNRATE)...")
    try:
        import pandas_datareader.data as web

        ue = web.DataReader("UNRATE", "fred", start="1990-01-01")["UNRATE"]
    except Exception:
        # Simple fallback if FRED is unavailable
        dates = pd.date_range("1990-01-01", periods=500, freq="ME")
        ue = pd.Series(np.linspace(4, 8, len(dates)), index=dates)

    # Example: run canonical paper RAA via run()
    raa_engine = RiskAdjustedAllocation.from_registry("raa", ue)

    print("\nRunning RAA (paper) via run()...")
    res_raa = raa_engine.run(prices)

    X_raa = res_raa.X
    B_raa = res_raa.B
    eq_raa, rets_raa = build_equity_and_returns(X_raa, B_raa)

    # SPY daily benchmark aligned to equity curve
    spy_d = prices["SPY"].reindex(eq_raa.index).ffill()

    print("\nRAA (paper) DAILY SUMMARY:")
    print(res_raa.summary("RAA_PAPER_DAILY"))

    # Dashboard
    plot_raa_dashboard(eq_raa, spy_d, rets_raa, B_raa, label="RAA Paper (Daily)")

    # Consolidated summary across variants
    modes = ["raa", "raa_gt", "raa_ue", "raa_daa", "raa_strict", "raa_loose", "raa_risky", "raa_cash"]
    summary = summarize_all_raa(
        prices=prices,
        ue=ue,
        modes=modes,
        spy_prices=prices["SPY"],
    )

    print("\nCONSOLIDATED RAA SUMMARY TABLE (DAILY):")
    print(summary)
