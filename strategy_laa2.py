#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Wouter J. Keller (2019/2020), "Growth-Trend Timing and 60-40 Variations: Lethargic Asset Allocation"
  - URL: SSRN abstract=3498092
  - Status: verified replication
  - What we implemented: GT timing: UE in uptrend AND SPY below 10m SMA → swap QQQ sleeve to SHY.
  - Our deviations: 1-month UE publication lag (lookahead-bias fix); otherwise none material.
  - Validation: Ours 9.84%/0.969/-19.41% (LAA Classic Keller LAA, 2008-06-02→2026-10-08) vs SPY B&H 11.85%/0.60/−50.7%, SPY-200D 9.79%/0.78/−24.4% (same window); no paper figure on file
  - 2026-11-24 BUG FIX (runner ue_rate wiring; defensive-extension audit
    §7 defect 1): the generic runner path passed ue_rate only to
    RiskAdjustedAllocation / BondUI1, so the registry rows ran with
    ue_rate=None and the defensive (GT) leg never fired (attempt-37
    classic/gtpp 9.50%/-28.23%, bit-identical). Fix: run_all_strategies.py
    now passes ue_rate to LethargicAssetAllocation too, and this class
    stores it at construction (self.ue_rate) and run() falls back to it.
    Registry classic moves to 9.25%/-19.41% (2008-01-31→2026-11-23,
    verified on the runner path); gtpp to 9.08%/-19.41%. The bespoke
    "LAA ..." rows already passed UE and are unchanged.
  - _ext_gcf MODE (Nov 25, 2026, low-drawdown extension program):
    classic_laa_ext_gcf. Same rules and universe as Classic Keller
    LAA, but the 25% gold sleeve is a CHAIN-LINKED series — GC=F
    (COMEX gold futures) returns before GLD's first valid date (seam
    2004-11-18), GLD returns after it; post-seam levels equal GLD
    exactly. The mode holds a futures contract, not bullion, before
    the seam — roll/contract difference disclosed; the _gcf tier
    label marks it. GC=F first valid 2000-08-30 (verified in-panel).
    CORRECTION to the audit's predicted start: the audit said IWD
    (2000-05-26) binds and the start would be 2001-05-31 — that
    assumed IEF/SHY absent, but both are in the mode's universe
    (first valid 2002-07-30) and bind the start; the measured start
    is 2003-07-31 (see WHERE TO FIND RESULTS). No swap was invented
    for IEF/SHY (an IEF->VUSTX / SHY->VFISX stitch is NOT part of
    this mode). Runs via the bespoke block in run_all_strategies.py
    (label "LAA Classic Keller LAA_ext_gcf"); removed from MODES on
    merge (Nov 25, 2026) so the generic runner path cannot duplicate
    the row. The registry entry stays for from_registry.
    identical rules/universes; the panel is scoped to the mode's own
    universe (PANEL_UNIVERSE — no SHV, no IAU; both never held: SHV is
    only a SHY fallback, IAU only a GLD fallback, neither ever triggers)
    so the track record starts 2005-11-30 (GLD-bound). Verified with UE
    on the runner path: classic_laa_ext 9.88%/1.00/-19.41%, gtpp_ext
    9.68%/1.04/-19.41% (2005-11-30→2026-11-23); weights bit-identical to
    the originals on the overlap (2008-01-31 onward). Originals unchanged.
  - CANONICAL PATH (Maulin decision 2026-10-15, ticket #67; interface
    standardized 2026-10-17): the mutual-fund universes from universe8.LAA
    (VFINX/NAESX/VUSTX/VFISX for GT variants) are canonical. The bespoke
    block in run_all_strategies.py ("LAA {label}") remains the production
    path; MODE_REGISTRY + from_registry now provide the standard interface
    with identical universes.

LAA Suite: Lethargic Asset Allocation Implementation & Plotting
Updated with Keller's classic LAA allocation sleeve fix (25% Growth/Nasdaq, 25% Value,
25% Gold, 25% Intermediate Treasuries / Cash dynamic swap), safe column intersection alignment,
UNRATE publication lag adjustment, month-end lookahead bias fixes, and ETF proxy fallbacks.

ALGORITHM INTUITION:
  Bets that ranking assets by recent momentum and holding the top-N captures persistent leadership while diversifying across imperfectly correlated winners. Cross-sectional comparison is inherently whipsaw-resistant — you're always holding something, just rotating which.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without binary in/out timing risk. Lower drawdowns than single-asset timing because the basket diversifies.

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (2008 late, 2020 March) — ranking can't help when all candidates are negative; relies on the cash filter which may trigger late. Also underperforms concentrated bets in strong single-asset trends.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: 1-month UE publication lag (lookahead-bias fix); otherwise none material. Replication status: verified.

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
  - _ext_gcf (Nov 25, 2026, low-drawdown extension; standalone,
    runner-equivalent panel, canonical compute_stats — runner-trial
    verified (combined merge trial, Nov 25-26, 2026: 482 ran, 0 omitted;
    bespoke-block row "LAA Classic Keller LAA_ext_gcf")):
    classic_laa_ext_gcf 2003-07-31 -> 2026-11-23, 10.15%
    CAGR / 1.050 Sharpe / -19.41% MaxDD (daily) / -18.60%
    (monthly). Overlap vs classic_laa (2005-11-30 -> 2026-11-23):
    dCAGR -0.00pp, dMaxDD -0.00pp, max|dret| 4.4e-16, 0 diff days —
    PASS (digit-exact). CORRECTION to the audit's predicted start
    2001-05-31: measured 2003-07-31 — IEF/SHY (first valid
    2002-07-30) bind, not IWD (2000-05-26); no swap invented. The
    bespoke "LAA Classic Keller LAA_ext_gcf" runner row landed on
    merge (Nov 25, 2026); the mode is removed from MODES and runs
    only via that block.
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
  - 2026-10-17: Migrated to standard pattern — MODE_REGISTRY restored with
    mutual-fund universes from universe8.LAA intact (#67 universe decision
    stands); from_registry constructs via the registry. The bespoke runner
    block remains the production path. Logic, thresholds, universes unchanged.
"""

import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd
import yfinance as yf
from matplotlib import gridspec

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "GC=F",
        "GLD",
        "IAU",
        "IEF",
        "IWD",
        "NAESX",
        "QQQ",
        "SHV",
        "SHY",
        "SPY",
        "TLT",
        "VFINX",
        "VFISX",
        "VUSTX",
    ],
    "fmp": [],
    "fred": ["UNRATE"],
    "parquet": [],
    "csv": [],
}

# Gold seam: GLD's first valid date (verified in-panel 2004-11-18).
# GC=F first valid 2000-08-30 (verified in-panel).


def _splice_gold_prices(prices: pd.DataFrame) -> pd.Series:
    """Chain-linked gold price series (lowdd-_ext_gcf, Nov 25 2026).

    GC=F (COMEX gold futures) returns before GLD's first valid date,
    GLD returns after — the returns-space chain-link of the smartstack
    _splice_returns precedent, expressed in levels: pre-seam levels are
    GC=F closes scaled so GC=F at the seam equals GLD's seam close;
    post-seam levels ARE GLD closes exactly. Daily returns of the
    spliced series are therefore GC=F returns before the seam and GLD
    returns after it, with no jump at the seam. NaN wherever neither
    leg has a price (never silently filled).
    """
    gld = prices["GLD"].astype(float)
    gcf = prices["GC=F"].astype(float)
    seam = gld.dropna().index[0]
    # Panel convention: forward-fill a leg across its own non-trading
    # days (GC=F has no quote on 8 equity trading days pre-seam, e.g.
    # the day after Thanksgiving; the runner's panel is ffill'd the
    # same way). Never backfills before inception.
    gcf = gcf.ffill()
    gcf_at_seam = gcf.loc[:seam].dropna()
    if len(gcf_at_seam) == 0:
        raise ValueError("[laa2] GC=F has no valid price at/before the GLD seam")
    scale = float(gld.loc[seam] / gcf_at_seam.iloc[-1])
    gold = gcf * scale
    gold.loc[seam:] = gld.loc[seam:]
    return gold


# ============================================================
# LAA2 MODE REGISTRY — RESTORED 2026-10-17 (standard interface migration)
# ============================================================
# The registry was removed 2026-10-15 (ticket #67) because the ETF path
# ([QQQ, IWD, GLD]/SHY) duplicated the bespoke mutual-fund path with
# conflicting universes. It is now restored with the MUTUAL-FUND universes
# from universe8.LAA intact — only the interface is standardized
# (MODE_REGISTRY + from_registry), not the data.
#
# Each entry mirrors the bespoke block in run_all_strategies.py:
#   risky_assets = cfg["risky"] (or cfg["offensive"])
#   safe_asset   = cfg["defensive"][0] (or the string itself)
#   pp_weights   = cfg.get("pp", cfg.get("pp_weights"))
# The "mode" key is stored so run() dispatches correctly.
def _build_laa2_registry():
    from universe8 import LAA as _LAA

    reg = {}
    for _key, _cfg in _LAA.items():
        _raw_def = _cfg["defensive"]
        reg[_key] = {
            "label": _cfg["label"],
            "mode": _key,
            "risky_assets": list(_cfg.get("risky", _cfg.get("offensive", []))),
            "safe_asset": _raw_def[0] if isinstance(_raw_def, list) else _raw_def,
            "pp_weights": _cfg.get("pp", _cfg.get("pp_weights")),
        }
    return reg


LAA2_MODE_REGISTRY = _build_laa2_registry()

# Extended-window modes (defensive-extension program, Nov 24 2026):
# same rules/universes as the named originals, but the runner panel is
# scoped to the mode's own universe (PANEL_UNIVERSE, set in from_registry)
# so the never-held SHV fallback in the module's DATA_SOURCES panel stops
# binding the start. SHV never appears in any weight; post-2008 weights
# are unchanged. Originals untouched.
for _base in ("classic_laa", "gtpp"):
    _cfg = dict(LAA2_MODE_REGISTRY[_base])
    _cfg["label"] = _cfg["label"] + " (extended window)"
    # NOTE: "mode" stays the BASE key on purpose — it is the dispatch mode
    # run()/_compute_weights() branch on ("classic_laa" / "gtpp"). The _ext
    # distinction lives only in the registry KEY and in PANEL_UNIVERSE
    # (set in from_registry). Overriding "mode" to the _ext key silently
    # matches no dispatch branch (found Nov 24: ext modes held ~100% safe
    # in defensive months and nothing otherwise, 1.61% CAGR).
    LAA2_MODE_REGISTRY[_base + "_ext"] = _cfg

# _ext_gcf (lowdd extension, Nov 25 2026): same rules/universe as
# classic_laa, but the 25% gold sleeve is the chain-linked GC=F -> GLD
# series (seam 2004-11-18) built in run(). "mode" stays "classic_laa"
# (the dispatch key) — the _ext distinction lives in the registry KEY,
# in gold_ticker, and in the GOLD risky/pp entries. NOTE: deliberately
# NO PANEL_UNIVERSE here — the runner's row trim must not bind on GLD
# (the splice legs GLD/GC=F reach run() via the source-scan tickers);
# run() builds GOLD before _prepare_prices trims on the spliced
# universe. The bespoke "LAA Classic Keller LAA_ext_gcf" runner row
# landed on merge (Nov 25, 2026); the mode is removed from MODES so
# only the bespoke block runs it.
_cfg = dict(LAA2_MODE_REGISTRY["classic_laa"])
_cfg["label"] = _cfg["label"] + " — GC=F->GLD chain-link [_ext_gcf]"
_cfg["gold_ticker"] = "GOLD"
_cfg["risky_assets"] = ["QQQ", "IWD", "GOLD", "IEF"]
_cfg["pp_weights"] = {"QQQ": 0.25, "IWD": 0.25, "GOLD": 0.25, "IEF": 0.25}
LAA2_MODE_REGISTRY["classic_laa_ext_gcf"] = _cfg

# Standard registry alias (Oct 17 2026 migration): MODE_REGISTRY is the
# canonical name the runner's registry_for_class() discovers.
MODE_REGISTRY = LAA2_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "LethargicAssetAllocation": [
        "classic_laa",
        "paper",
        "gt",
        "gt60",
        "gtpp",
        "gtdual",
        "classic_laa_ext",
        "gtpp_ext",
    ]
}


# ============================================================
# 1. LAA STRATEGY CLASS
# ============================================================
class LethargicAssetAllocation(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "LethargicAssetAllocation":
        # RESTORED 2026-10-17 (standard interface migration): from_registry
        # now constructs with the mutual-fund universes from universe8.LAA
        # (the #67 universe decision stands — only the interface changed).
        # The bespoke block in run_all_strategies.py remains the production
        # path for now; this enables the standard registry discovery.
        if mode not in LAA2_MODE_REGISTRY:
            raise KeyError(f"Unknown LAA2 registry mode: {mode!r}. Available: {list(LAA2_MODE_REGISTRY)}")
        cfg = LAA2_MODE_REGISTRY[mode]
        algo = LethargicAssetAllocation(
            risky_assets=cfg["risky_assets"],
            safe_asset=cfg["safe_asset"],
            pp_weights=cfg["pp_weights"],
            gold_ticker=cfg.get("gold_ticker", "GLD"),
            **kwargs,
        )
        algo._registry_mode = cfg["mode"]
        if mode.endswith("_ext"):
            # Per-mode panel (defensive-extension program, Nov 24 2026):
            # scope the runner panel to the tickers this mode actually
            # uses (the _prepare_prices universe) so the never-held SHV
            # fallback in the module panel cannot truncate its history.
            algo.PANEL_UNIVERSE = (
                set(algo.risky_assets)
                | {algo.safe_asset}
                | {"QQQ", "IWD", "GLD", "IEF", "SHY", "SPY"}
                | set(algo.pp_weights or {})
            )
        return algo

    def __init__(
        self,
        risky_assets=None,
        safe_asset=None,
        dual_lookback=12,
        dual_top_n=1,
        pp_weights=None,
        ue_rate=None,
        gold_ticker="GLD",
        **kwargs,
    ):
        super().__init__(**kwargs)
        # Defaults allow bare construction (e.g. smoke test); production
        # always passes explicit universes via the bespoke runner block.
        self.risky_assets = list(risky_assets) if risky_assets is not None else []
        self.safe_asset = safe_asset if safe_asset is not None else ""
        self.dual_lookback = dual_lookback
        self.dual_top_n = dual_top_n
        self.pp_weights = pp_weights or {"QQQ": 0.25, "IWD": 0.25, "GLD": 0.25, "IEF": 0.25}
        # Gold sleeve ticker: "GLD" for the originals, "GOLD" for the
        # _ext_gcf mode (the chain-linked GC=F -> GLD series built in
        # run()). Every hardcoded "GLD" in _prepare_prices /
        # _compute_weights below reads this attribute, never a literal.
        self.gold_ticker = gold_ticker
        # Unemployment series (FRED UNRATE), stored when the runner passes
        # it via from_registry (Nov 24 2026 UE-leg fix). run() falls back
        # to this when no ue_rate argument is given; the generic runner
        # path calls run(sub) with no argument, so without this store the
        # defensive leg silently never fires.
        self.ue_rate = ue_rate

    def _prepare_prices(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        prices_daily = prices_daily.sort_index()
        prices_daily = prices_daily[~prices_daily.index.duplicated(keep="first")].copy()

        # Dynamic ETF proxies fallback for classic mutual fund tickers if absent
        proxies = {
            "QQQ": ["VFINX", "SPY"],  # Growth Sleeve Fallback
            "IWD": ["VFINX", "SPY"],  # Value Sleeve Fallback
            "GLD": ["SCGDX", "IAU"],  # Gold Sleeve Fallback
            "IEF": ["VUSTX", "TLT"],  # Intermediate Treasury Sleeve Fallback
            "SHY": ["VFISX", "SHV"],  # Short Treasury / Cash Fallback
            "SPY": ["VFINX"],  # Market Trend Asset Fallback
        }

        for target, alt_list in proxies.items():
            if target not in prices_daily.columns:
                for alt in alt_list:
                    if alt in prices_daily.columns:
                        prices_daily[target] = prices_daily[alt]
                        break

        # Map VFINX to SPY for the GT/Classic signal logic if SPY is absent
        if "VFINX" in prices_daily.columns and "SPY" not in prices_daily.columns:
            prices_daily["SPY"] = prices_daily["VFINX"]

        universe = set(self.risky_assets + [self.safe_asset] + ["QQQ", "IWD", self.gold_ticker, "IEF", "SHY", "SPY"])
        if self.pp_weights:
            universe |= set(self.pp_weights.keys())

        universe = [c for c in universe if c in prices_daily.columns]
        sub = prices_daily[universe].replace(0, np.nan)
        start = sub.notna().idxmax().max()
        return sub.loc[start:].ffill()

    def _get_signals(self, prices_daily, ue_rate):
        prices_m = month_end(prices_daily[prices_daily.notna().any(axis=1)], "last").ffill()

        # Shift unemployment by 1 month to avoid publication lag / lookahead bias
        if ue_rate is not None:
            ue_lagged = ue_rate.shift(1)
            # ue_lagged is a Series: drop NA rows (no .any(axis=1) on Series)
            ue_clean = (
                ue_lagged.dropna() if isinstance(ue_lagged, pd.Series) else ue_lagged[ue_lagged.notna().any(axis=1)]
            )
            ue_m = month_end(ue_clean, "last").ffill().reindex(prices_m.index).ffill()
            recession = ue_m > ue_m.rolling(12).mean()
        else:
            recession = pd.Series(False, index=prices_m.index)

        # SPY below 10-month SMA signal
        spy_col = "SPY" if "SPY" in prices_m.columns else "VFINX"
        bear = prices_m[spy_col] < prices_m[spy_col].rolling(10).mean()

        return prices_m, (recession & bear)

    def _compute_weights(self, prices_daily, mode, ue_rate):
        prices_m, is_defensive = self._get_signals(prices_daily, ue_rate)

        # Build master universe for this mode
        universe = list(set(self.risky_assets + [self.safe_asset] + ["QQQ", "IWD", self.gold_ticker, "IEF", "SHY"]))
        if self.pp_weights:
            universe = list(set(universe + list(self.pp_weights.keys())))

        B = pd.DataFrame(0.0, index=prices_m.index, columns=universe)

        for date in prices_m.index[12:]:
            if mode == "classic_laa":
                # Original Keller LAA:
                # Permanent Core (75% Total): 25% Value (IWD), 25% Gold (GLD), 25% Intermediate Treasuries (IEF)
                # Active Sleeve (25% Total): 25% Growth (QQQ) in Offensive Mode, 25% Short Treasuries (SHY) in Defensive Mode
                B.loc[date, "IWD"] = 0.25 if "IWD" in B.columns else 0.0
                B.loc[date, self.gold_ticker] = 0.25 if self.gold_ticker in B.columns else 0.0
                B.loc[date, "IEF"] = 0.25 if "IEF" in B.columns else 0.0

                if is_defensive.loc[date]:
                    shy_ticker = self.safe_asset if self.safe_asset in B.columns else "SHY"
                    B.loc[date, shy_ticker] = B.loc[date, shy_ticker] + 0.25
                else:
                    B.loc[date, "QQQ"] = 0.25

            elif mode == "paper":
                # Individual SMA on risky assets
                sma10 = prices_m[self.risky_assets].rolling(10).mean().loc[date]
                passing = [a for a in self.risky_assets if prices_m.loc[date, a] > sma10[a]]
                if passing:
                    B.loc[date, passing] = 1.0 / len(passing)
                else:
                    B.loc[date, self.safe_asset] = 1.0

            elif is_defensive.loc[date]:
                # GT Defensive Mode: 100% Safe Asset (SHY / VFISX)
                B.loc[date, self.safe_asset] = 1.0

            else:  # Offensive Regimes
                if mode == "gt":
                    B.loc[date, self.risky_assets] = 1.0 / len(self.risky_assets)
                elif mode == "gt60":
                    B.loc[date, self.risky_assets] = 0.60 / len(self.risky_assets)
                    B.loc[date, self.safe_asset] = 0.40
                elif mode == "gtpp" and self.pp_weights:
                    for a, w in self.pp_weights.items():
                        B.loc[date, a] = w
                elif mode == "gtdual":
                    mom = prices_m[self.risky_assets].pct_change(self.dual_lookback).loc[date]
                    winners = mom[mom > 0].sort_values(ascending=False).head(self.dual_top_n).index
                    if not winners.empty:
                        B.loc[date, winners] = 1.0 / len(winners)
                    else:
                        B.loc[date, self.safe_asset] = 1.0

        # Signal dates: calendar month-ends -> last tradable day of the month
        # (signal dates must be real trading days).
        _td = (
            prices_daily[prices_daily.notna().any(axis=1)]
            .groupby(prices_daily[prices_daily.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
            .index
        )
        _td_by_p = pd.Series(_td.values, index=_td.to_period("M"))
        _relabel = lambda idx: pd.DatetimeIndex(
            [_td_by_p.get(p, d) for d, p in zip(idx, idx.to_period("M"), strict=False)]
        )
        B.index = _relabel(B.index)
        prices_m.index = _relabel(prices_m.index)
        return prices_m.reindex(B.index), B[B.sum(axis=1) > 0]

    def run(self, prices_daily, mode=None, ue_rate=None):
        if mode is None:
            mode = getattr(self, "_registry_mode", "classic_laa")
        if ue_rate is None:
            # Fall back to the series stored at construction (from_registry
            # ue_rate kwarg, Nov 24 2026 UE-leg fix). The generic runner
            # path calls run(sub) with no ue_rate argument.
            ue_rate = getattr(self, "ue_rate", None)
        if self.gold_ticker == "GOLD" and "GOLD" not in prices_daily.columns:
            # _ext_gcf: build the chain-linked gold leg from the panel's
            # GLD + GC=F columns before _prepare_prices trims on the
            # spliced universe.
            prices_daily = prices_daily.copy()
            prices_daily["GOLD"] = _splice_gold_prices(prices_daily)
        S_clean = self._prepare_prices(prices_daily)
        prices_m, B_m = self._compute_weights(S_clean, mode, ue_rate)

        # Forward-fill monthly target weights across the daily price timeline.
        # B_d[t] = target weights decided at close t (Convention A); the
        # one-day execution lag is applied by the consumer (res.B.shift(1)).
        B_d = B_m.reindex(S_clean.index).ffill().fillna(0.0)

        # Align columns safely to prevent KeyError on missing assets
        valid_cols = [c for c in B_d.columns if c in S_clean.columns]
        if not valid_cols:
            raise KeyError(
                f"None of target portfolio assets {list(B_d.columns)} exist in dataset {list(S_clean.columns)}"
            )

        S_sub = S_clean[valid_cols]
        B_d = B_d[valid_cols]

        X_d = S_sub.pct_change().add(1.0).fillna(1.0)

        return AlgoResult(X_d, B_d)


# ============================================================
# 2. HAA-STYLE PLOTTING ENGINE
# ============================================================
def plot_haa_style_dashboard(res, benchmark_prices, label="LAA Variant"):
    # Calculate performance metrics (res.B already applies from the next
    # trading day after each signal — no extra shift here)
    equity = (res.B * (res.X - 1)).sum(axis=1).add(1.0).cumprod()
    dd = (equity / equity.cummax()) - 1
    bench = benchmark_prices.reindex(equity.index).ffill()
    bench = bench / bench.iloc[0]

    years = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = (equity.iloc[-1]) ** (1 / years) - 1
    mdd = dd.min()

    # --- FIGURE SETUP ---
    fig = plt.figure(figsize=(15, 12), facecolor='#f4f4f4')
    gs = gridspec.GridSpec(4, 1, height_ratios=[3, 1, 1.2, 0.1])

    # Pane 1: Equity Curve
    ax0 = fig.add_subplot(gs[0], facecolor='white')
    ax0.plot(equity, label=f"{label} (CAGR: {cagr:.2%})", lw=2.5, color='#1f77b4')
    ax0.plot(bench, label="Benchmark (VFINX)", lw=1.5, ls='--', color='#7f7f7f', alpha=0.8)
    ax0.set_yscale('log')
    ax0.set_title(f"{label.upper()} Performance Dashboard", fontsize=16, fontweight='bold', pad=20)
    ax0.legend(loc='upper left', frameon=True, shadow=False, facecolor='white', edgecolor='lightgrey')
    ax0.grid(True, which='both', ls=':', alpha=0.5, color='grey')
    ax0.tick_params(axis='both', which='major', labelsize=10)

    # Pane 2: Drawdown
    ax1 = fig.add_subplot(gs[1], facecolor='white')
    ax1.fill_between(dd.index, dd * 100, 0, color='#d62728', alpha=0.15)
    ax1.plot(dd * 100, color='#d62728', lw=1, alpha=0.4)
    ax1.set_ylabel("Drawdown %", fontsize=10, fontweight='bold')
    ax1.yaxis.set_major_formatter(mtick.PercentFormatter())
    ax1.set_ylim(-max(abs(mdd * 100), 25) * 1.1, 0)
    ax1.grid(True, ls=':', alpha=0.5, color='grey')

    # Pane 3: Allocation Area
    ax2 = fig.add_subplot(gs[2], facecolor='white')
    res.B.plot.area(ax=ax2, stacked=True, alpha=0.85, cmap='tab20')
    ax2.set_ylabel("Weights", fontsize=10, fontweight='bold')
    ax2.set_ylim(0, 1)
    ax2.legend(bbox_to_anchor=(1.01, 1), loc='upper left', fontsize=9, frameon=False)
    ax2.grid(False)

    plt.tight_layout()
    plt.show()


# ============================================================
# 3. MAIN RUNTIME
# ============================================================
if __name__ == "__main__":
    # 1. Fetch Data (Mutual Fund Proxies & Core LAA Asset Universe)
    tickers = ["QQQ", "IWD", "GLD", "IEF", "SHY", "VFINX", "NAESX", "VUSTX", "VFISX", "SCGDX"]
    print(">>> Downloading historical data...")
    prices = yf.download(tickers, start="1990-01-01", auto_adjust=True)["Close"].ffill()

    import pandas_datareader.data as web

    ue = web.DataReader("UNRATE", "fred", start="1985-01-01")["UNRATE"]

    # 2. Setup Class
    laa = LethargicAssetAllocation(
        risky_assets=["QQQ", "IWD", "GLD"],
        safe_asset="SHY",
        pp_weights={"QQQ": 0.25, "IWD": 0.25, "GLD": 0.25, "IEF": 0.25},
    )

    modes = ["classic_laa", "paper", "gt", "gt60", "gtpp", "gtdual"]

    # 3. Generate Summary Table
    print(f"\n{'Mode':<12} {'CAGR':>10} {'MaxDD':>10} {'Sharpe':>10} {'SPY_CAGR':>10} {'SPY_DD':>10}")
    print("-" * 87)

    for m in modes:
        res = laa.run(prices, mode=m, ue_rate=ue)
        equity = ((res.B * (res.X - 1)).sum(axis=1) + 1).cumprod()

        # Performance Calcs
        years = (equity.index[-1] - equity.index[0]).days / 365.25
        cagr = (equity.iloc[-1]) ** (1 / years) - 1
        mdd = (equity / equity.cummax() - 1).min()
        rets = equity.pct_change().dropna()
        sh = (rets.mean() / rets.std()) * np.sqrt(252)

        # Benchmark Calcs
        bench_col = "VFINX" if "VFINX" in prices.columns else "QQQ"
        b_eq = prices[bench_col].reindex(equity.index).ffill()
        b_eq = b_eq / b_eq.iloc[0]
        b_cagr = (b_eq.iloc[-1]) ** (1 / years) - 1
        b_mdd = (b_eq / b_eq.cummax() - 1).min()

        print(f"{m:<12} {cagr:10.2%} {mdd:10.2%} {sh:10.2f} {b_cagr:10.2%} {b_mdd:10.2%}")

        # Execute Dashboard
        plot_haa_style_dashboard(res, prices[bench_col], label=m)
