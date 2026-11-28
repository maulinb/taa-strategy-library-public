#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Keller & van Putten (2012), "Generalized Momentum and Flexible Asset Allocation"
  - URL: SSRN 2193735
  - Status: verified replication
  - What we implemented: Rank 7 funds on mom/vol/corr: L=1·rank(R)+0.5·rank(V)+0.5·rank(C); top 3; negative 4m return → cash.
  - Our deviations: FIXED Oct 8 2026 to exact paper spec (was: top-4 by 12m ret/vol with dead crash branch). Replication: 14.02% CAGR 1998–2012 vs paper ~14.2%.
  - Validation: Ours 14.02% (1998-2012 (full), MF proxies, QRAAX→^SPGSCI) vs paper ~14.2% (1998–2012) vs BestFolio rebuild 14.6% (1998–2012) — match; NOTE: spy200 'FAA' row 6.55%/0.5085/-32.21% is PRE-FIX (old top-4, no crash filter). NOTE: __main__ demo runs 2008+ daily-data variant (6.81% CAGR/-10.27% MaxDD), not the 1998-2012 paper replication above.
  - _ext modes (Nov 25, 2026; low-drawdown audit §3): faa2_ext, faa2_sahm_ext,
    FlexibleAssetAllocation_ext (copy of faa2_sahm) — same rules; VEA leg
    chain-linked from EFA and BND leg from AGG, both at the ETFs' first
    valid dates 2007-07-26 (VEA) / 2007-04-10 (BND). PROXY, different
    index: EFA is the MSCI EAFE index vs VEA's FTSE Developed index; AGG
    vs BND are the same Bloomberg US Aggregate index via two issuers
    (splice-equivalent leg). Measured overlap costs (panel, total-return
    legs): EFA vs VEA −0.45pp/yr (2007-07-26→2026-11-23); AGG vs BND ~0.
    The ranking panel keeps SPY as an 8th ranked column exactly as the
    original (compute_monthly_weights ranks every panel column); the
    proxies EFA/AGG are never ranked. Earliest start 2006-06-30 (DBC
    2006-02-06 binds at +4m). Trial (Nov 25, 2026): overlap window
    reproduces the original to the digit for all three modes; full windows
    2006-06-30→2026-11-23 (CAGR/Sharpe/MaxDD-d/MaxDD-m): faa2_sahm_ext
    8.69%/0.91/−17.31%/−11.27%; faa2_ext 8.53%/0.93/−10.59%/−9.05%;
    FlexibleAssetAllocation_ext 8.69%/0.91/−17.31%/−11.27% (identical to
    faa2_sahm_ext, as designed — same config, same panel).

Flexible Asset Allocation (FAA) — Keller & van Putten (2012)
Monthly Signal + Daily Fixed-Shares
Plots in exact HAA-style dashboard (4 panels, log equity, vol, DD, allocation)

Implements the paper's generalized (RAVC) ranking exactly:
    L_i = wR * rank(r_i) + wV * rank(v_i) + wC * rank(c_i)   (lower is better)
  r_i : 4-month total-return momentum      (rank 1 = highest return)
  v_i : 4-month volatility, annualized     (rank 1 = lowest vol)
  c_i : 4-month avg pairwise correlation   (rank 1 = lowest correlation)
  paper weights: wR = 1.0, wV = 0.5, wC = 0.5.

Each month the top N = 3 funds are held equal-weighted; any selected fund
with negative 4-month return momentum is replaced by the safe asset
(paper: VFISX; here the SHY ETF equivalent). Monthly signal, held through
the following month (no lookahead).
TIMING: run_daily_direct() returns signal-date weights: B.loc[t] is the
target decided at close t. Apply B.shift(1) before daily returns (the
runner does); AlgoResult equity read standalone is not timing-safe.

CITATION: Wouter J. Keller & Hugo S. van Putten, "Generalized Momentum and
Flexible Asset Allocation (FAA): An Heuristic Approach", SSRN 2193735,
Dec 2012 (draft v0.98). Paper reports ~14.2%/yr over 1998-2012 on the
paper's own funds (BestFolio rebuild: 14.6%).

Created: January 2026
Rewritten to paper spec: Oct 8 2026 (was: top-4 by 12m ret/vol with a
dead crash-protection branch that could never trigger).

ALGORITHM INTUITION:
  Bets that ranking assets by recent momentum and holding the top-N captures persistent leadership while diversifying across imperfectly correlated winners. Cross-sectional comparison is inherently whipsaw-resistant — you're always holding something, just rotating which.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without binary in/out timing risk. Lower drawdowns than single-asset timing because the basket diversifies. Validated: Ours 14.02% (1998-2012 (full), MF proxies, QRAAX→^SPGSCI) vs paper ~14.2% (1998–2012) vs BestFolio rebuild 14.6% (1998–2012) — match; NOTE: spy200 'FAA' row 6.55%/0.5085/-32.21% is PRE-FIX (old top-4,

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (2008 late, 2020 March) — ranking can't help when all candidates are negative; relies on the cash filter which may trigger late. Also underperforms concentrated bets in strong single-asset trends.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: FIXED Oct 8 2026 to exact paper spec (was: top-4 by 12m ret/vol with dead crash branch). Replication: 14.02% CAGR 1998–2012 vs paper ~14.2%. Replication status: verified.

  Sahm-gated variants (#78, added 2026-10-15 per Maulin's decision): every
  registry mode has a "<mode>_sahm" twin that is identical except the
  defensive trigger is gated by the Sahm Rule recession indicator
  (data/sahm_gate.py; Sahm >= 0.5 on monthly UNRATE with one-month release
  lag). The strategy goes defensive only when its own defensive signal fires
  AND the Sahm Rule signals a recession; otherwise it stays risk-on.
  Research (research/beargate_reentry/, Oct 2026): +0.7pp to +3.7pp CAGR
  across the 10 defensive algos, ~80% fewer false defensive months, at the
  cost of halved crisis hit rate. Existing modes are untouched.

  Tie-break enforcement (Nov 18, 2026): the spec always defined
  composite-score ties to go to the earlier fund in the fixed universe
  order, but the code ranked L in the runner panel's column order, which
  varied per process (set iteration) — faa2 CAGRs 7.22/7.55/8.35/7.27%
  across four runs. compute_monthly_weights now reorders L to
  RISKY_ASSETS order before rank(method="first") (any extra panel ticker
  falls back to alphabetical order at the end), and
  run_all_strategies.py sorts per-run tickers so every panel is
  deterministic. No change to the paper rule itself.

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
  - Strategy-specific:
      data/faa2_paper_replication.csv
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
import yfinance as yf
from matplotlib import gridspec

from algo import Algo
from result import AlgoResult
from taa_common.ext_splice import scope_like_runner, splice_and_scope
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["AGG", "BND", "DBC", "EFA", "SHY", "SPY", "VEA", "VNQ", "VTI", "VWO"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# =============================================
# FAA UNIVERSE (ETF proxies)
# =============================================

RISKY_ASSETS = ["VTI", "VEA", "VWO", "BND", "SHY", "DBC", "VNQ"]

# =============================================
# FAA Strategy Class
# =============================================

# =============================================
# FAA2 MODE REGISTRY
# =============================================
FAA2_MODE_REGISTRY = {
    "faa2": {
        "label": "Keller Flexible Asset Allocation (RAVC top-3)",
        "tickers": {"cash": "SHY"},
        "citation": (
            "Wouter J. Keller & Jan Willem Keuning (2012), "
            "'Flexible Asset Allocation'; RAVC top-3 by 4m return/vol/correlation."
        ),
    },
}

MODE_REGISTRY = FAA2_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"FlexibleAssetAllocation": ["faa2", "faa2_sahm", "faa2_ext", "faa2_sahm_ext", "flexibleassetallocation_ext"]}


# --- Sahm-gated variants (ticket #78; Maulin decision 2026-10-15) ---
# Each existing mode gets a "<mode>_sahm" twin that is IDENTICAL except the
# crash-protection (replacing negative-momentum picks with the safe asset)
# is gated by the Sahm Rule recession indicator: bad picks are only replaced
# when the Sahm Rule signals a recession, otherwise they are kept
# (research/beargate_reentry/, Oct 2026: +0.7pp to +3.7pp CAGR across the 10
# defensive algos, ~80% fewer false defensive months). Existing modes are
# untouched.
for _k in list(FAA2_MODE_REGISTRY):
    if _k.endswith("_sahm"):
        continue
    _cfg = dict(FAA2_MODE_REGISTRY[_k])
    _cfg["sahm_gate"] = True
    _cfg["label"] = _cfg.get("label", _k) + " (Sahm-gated)"
    FAA2_MODE_REGISTRY[_k + "_sahm"] = _cfg
del _k, _cfg


# --- Low-drawdown extensions (Nov 25, 2026; audit §3) ---
# faa2_ext / faa2_sahm_ext / flexibleassetallocation_ext: same rules; the
# VEA/BND legs are chain-linked from EFA/AGG (PROXY, different index for
# the VEA leg). flexibleassetallocation_ext copies the faa2_sahm config
# (the "FlexibleAssetAllocation" §13 row duplicates faa2_sahm); its runner
# key is lowercase because from_registry lowercases the mode. Overlap
# window reproduces the original to the digit. Earliest honest start
# 2006-06-30. Added after the Sahm loop on purpose: _ext modes get no
# auto-twins.
_FAA2_EXT_BASES = {
    "faa2_ext": "faa2",
    "faa2_sahm_ext": "faa2_sahm",
    "flexibleassetallocation_ext": "faa2_sahm",
}
for _ext, _base in _FAA2_EXT_BASES.items():
    _cfg = dict(FAA2_MODE_REGISTRY[_base])
    _cfg["label"] = _cfg.get("label", _base) + " [extended: VEA<-EFA, BND<-AGG proxy]"
    _cfg["_ext_splice"] = {"VEA": "EFA", "BND": "AGG"}
    FAA2_MODE_REGISTRY[_ext] = _cfg
del _ext, _base, _cfg, _FAA2_EXT_BASES


class FlexibleAssetAllocation(Algo):
    @staticmethod
    def from_registry(mode: str, **kwargs) -> "FlexibleAssetAllocation":
        key = mode.lower()
        if key not in FAA2_MODE_REGISTRY:
            raise ValueError(f"Unknown FAA2 registry mode: {mode}")
        cfg = FAA2_MODE_REGISTRY[key].copy()
        tickers = cfg.get("tickers", {})
        return FlexibleAssetAllocation(
            safe_asset=kwargs.pop("safe_asset", tickers.get("cash", "SHY")),
            config=cfg,
            sahm_gate=cfg.get("sahm_gate", False),
            _ext_splice=cfg.get("_ext_splice"),
            **kwargs,
        )

    PRICE_TYPE = "absolute"

    def __init__(
        self,
        risky_assets=None,
        safe_asset="SHY",
        n_select=3,
        mom_lb=4,
        vol_window=84,
        wR=1.0,
        wV=0.5,
        wC=0.5,
        sahm_gate=False,
        **kwargs,
    ):
        # _ext chain-link map (None for originals): {"real": "proxy"}.
        self._ext_splice_map = kwargs.pop("_ext_splice", None)
        # Paper spec: 4-month lookbacks for return/vol/correlation, top N=3,
        # ranking weights wR=1, wV=wC=0.5. ~6 months of history needed for
        # the 4m return + 84-trading-day vol/corr warmup.
        super().__init__(min_history_months=6, **kwargs)

        self.risky_assets = risky_assets or RISKY_ASSETS
        self.safe_asset = safe_asset
        self.n_select = n_select
        self.mom_lb = mom_lb
        self.vol_window = vol_window
        self.wR, self.wV, self.wC = wR, wV, wC
        self.sahm_gate = bool(sahm_gate)

    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        """Panel contract (Nov 25, 2026): compute_monthly_weights ranks
        EVERY panel column, so the panel must be exactly the original's
        8 columns (RISKY_ASSETS + SPY, the 8th ranked column) — never the
        proxies EFA/AGG, which the splice-map literals would otherwise add
        to tk. _ext modes chain-link VEA/BND from EFA/AGG and keep the
        same 8 columns; originals keep the same 8 columns with no splice.
        Rows trim to the common valid period in both paths (run()
        blanket-strips, so the panel must be column-scoped or the module
        trim re-binds the mode)."""
        _keep = list(dict.fromkeys(list(self.risky_assets) + ["SPY"]))
        ext = getattr(self, "_ext_splice_map", None)
        if ext:
            return splice_and_scope(panel, ext, _keep)
        return scope_like_runner(panel, _keep, column_scope=True)

    @staticmethod
    def _avg_corr_rank(
        daily_rets: pd.DataFrame, month_ends: pd.DatetimeIndex, window: int = 84, min_periods: int = 63
    ) -> pd.DataFrame:
        """Rank (1 = lowest) of each fund's average pairwise correlation with
        the other funds, over the trailing `window` trading days of daily
        returns, evaluated at each month-end. Mirrors the paper's factor C."""
        cols = list(daily_rets.columns)
        out = pd.DataFrame(index=month_ends, columns=cols, dtype=float)
        for m in month_ends:
            win = daily_rets.loc[:m].tail(window)
            if len(win) < min_periods:
                continue
            cm = win.corr()
            avg_corr = (cm.sum(axis=1) - 1.0) / (len(cols) - 1)  # ex-self mean
            out.loc[m] = avg_corr.rank(ascending=True)  # lower corr -> rank 1
        return out

    def compute_monthly_weights(self, prices: pd.DataFrame) -> pd.DataFrame:
        """Monthly FAA signal — Keller & van Putten (2012) RAVC rule.

        L_i = wR*rank(4m return, desc) + wV*rank(4m vol, asc)
              + wC*rank(avg 4m correlation, asc); hold top N equal-weighted;
        any pick with negative 4-month return momentum -> safe asset.
        """
        monthly = month_end(prices.dropna(how="all"), "last")

        # R: 4-month total-return momentum (paper: fixed 4m lookback)
        ret_lb = monthly.pct_change(self.mom_lb)

        # V: 4-month volatility from daily returns, annualized
        daily_rets = prices.pct_change()
        vol_lb = daily_rets.rolling(self.vol_window, min_periods=self.vol_window * 3 // 4).std() * np.sqrt(252)
        vol_lb_m = month_end(vol_lb.dropna(how="all"), "last")

        # C: 4-month average pairwise correlation rank (1 = lowest)
        c_rank = self._avg_corr_rank(daily_rets, monthly.index, window=self.vol_window)

        r_rank = ret_lb.rank(axis=1, ascending=False)  # higher return -> 1
        v_rank = vol_lb_m.rank(axis=1, ascending=True)  # lower vol    -> 1

        L = self.wR * r_rank + self.wV * v_rank + self.wC * c_rank

        # keep only months where every fund has a valid score (warmup)
        valid = L.notna().all(axis=1)
        L = L.loc[valid]
        ret_lb = ret_lb.loc[valid]

        # Deterministic tie-break (Nov 18, 2026): rank(method="first")
        # breaks composite-score ties by column position, but the runner's
        # panel column order used to vary per process (set iteration), so
        # identical L scores picked different funds run to run (faa2 CAGRs
        # 7.22/7.55/8.35/7.27% across four runs). The spec (§2/§6) defines
        # ties to go to the earlier fund in the fixed universe order, so
        # reorder L's columns to RISKY_ASSETS order before ranking; any
        # column outside the universe (e.g. an extra panel ticker such as
        # SPY) falls back to alphabetical order at the end. The runner now
        # also sorts panel columns, but this makes faa2 deterministic
        # regardless of the incoming column order.
        _universe_order = [c for c in self.risky_assets if c in L.columns] + sorted(
            c for c in L.columns if c not in self.risky_assets
        )
        order = L[_universe_order].rank(axis=1, ascending=True, method="first")  # lower L -> 1
        picked = order <= self.n_select

        # Crash protection (paper): replace any pick with negative 4m
        # return momentum by the safe asset (weights set BEFORE the drop,
        # per the authors' clarification to Kipnis). Each of the N slots is
        # 1/N: good picks keep their slot, bad picks' slots go to cash.
        bad = picked & (ret_lb < 0)
        if self.sahm_gate:
            # #78: gate crash protection on the Sahm Rule — negative-momentum
            # picks are only replaced by the safe asset when the Sahm Rule
            # signals a recession; otherwise they are kept (risk-on).
            from data.sahm_gate import sahm_trigger_at

            _sahm = sahm_trigger_at(L.index)
            bad = bad & _sahm.values[:, None]
        good = picked & ~bad

        n = float(self.n_select)
        w = good.astype(float) / n
        cash_w = bad.sum(axis=1) / n
        if self.safe_asset in w.columns:
            w[self.safe_asset] = w[self.safe_asset] + cash_w
        else:
            w[self.safe_asset] = cash_w

        # Keep the emitted weights frame itself deterministic: the boolean
        # ops above inherit the incoming panel's column order, so reorder
        # to the same universe order as the rank (extra columns last,
        # alphabetical) — the frame is then bit-identical for any input
        # column order, not just equal in value.
        w = w[[c for c in _universe_order if c in w.columns] + sorted(c for c in w.columns if c not in _universe_order)]

        return w.reindex(monthly.index).fillna(0.0)

    def run_daily_direct(self, prices: pd.DataFrame):
        monthly_weights = self.compute_monthly_weights(prices)
        B = monthly_weights.reindex(prices.index, method='ffill').fillna(0)
        X = prices.pct_change().add(1).fillna(1.0)
        return AlgoResult(X=X, B=B)

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, first_valid = self.strip_until_all_tickers_valid(S)
        res = self.run_daily_direct(S_clean)
        self._last_result = res
        return res


# =============================================
# HAA-STYLE DASHBOARD PLOTTING
# =============================================


def plot_faa_dashboard(equity, benchmark, port_rets, weights, label="FAA"):
    """Exact HAA-style 4-panel dashboard"""
    plt.figure(figsize=(14, 10))
    gs = gridspec.GridSpec(4, 1, height_ratios=[4, 1.5, 1.5, 1.5])

    # Panel 1: Equity curve (log scale)
    ax1 = plt.subplot(gs[0])
    equity.plot(ax=ax1, label=label, color='blue', lw=2)
    benchmark.plot(ax=ax1, label="SPY", color='black', ls='--', alpha=0.7)
    ax1.set_yscale('log')
    ax1.set_title(f"{label} vs SPY (Log Scale)", fontsize=14)
    ax1.legend(loc='upper left')
    ax1.grid(True, alpha=0.3)

    # Panel 2: Rolling volatility
    ax2 = plt.subplot(gs[1])
    port_rets.rolling(252).std().plot(ax=ax2, color='purple')
    ax2.set_title("Rolling 1-Year Volatility", fontsize=11)
    ax2.grid(True, alpha=0.3)

    # Panel 3: Drawdown
    ax3 = plt.subplot(gs[2])
    dd = equity / equity.cummax() - 1
    dd.plot(ax=ax3, color='red')
    ax3.fill_between(dd.index, dd, 0, color='red', alpha=0.15)
    ax3.set_title("Drawdown", fontsize=11)
    ax3.grid(True, alpha=0.3)

    # Panel 4: Allocation
    ax4 = plt.subplot(gs[3])
    weights.plot.area(ax=ax4, lw=0, stacked=True)
    ax4.set_title("Asset Allocation (%)", fontsize=11)
    ax4.set_ylim(0, 1)
    ax4.yaxis.set_major_formatter(mtick.PercentFormatter(xmax=1))
    ax4.legend(loc='center left', bbox_to_anchor=(1.02, 0.5), fontsize=9)

    plt.tight_layout()
    plt.show()


# =============================================
# MAIN
# =============================================


def main():
    print("=== FAA — Monthly Signal + Daily Fixed-Shares (HAA-Style Plot) ===\n")

    tickers = RISKY_ASSETS + ["SPY"]
    print("Downloading:", ", ".join(tickers))

    # Start 2008 to avoid proxy existence issues
    prices = yf.download(tickers, start="2008-01-01", auto_adjust=True)['Close']
    prices = prices.dropna(how='all')

    faa = FlexibleAssetAllocation()
    res = faa.run(prices)

    daily_rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
    equity = (1 + daily_rets).cumprod()
    benchmark = prices["SPY"].reindex(equity.index).ffill()

    years = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = (equity.iloc[-1] / equity.iloc[0]) ** (1 / years) - 1 if years > 0 else 0
    maxdd = (equity / equity.cummax() - 1).min() if not equity.empty else 0

    spy_cagr = (benchmark.iloc[-1] / benchmark.iloc[0]) ** (1 / years) - 1 if years > 0 else 0
    spy_maxdd = (benchmark / benchmark.cummax() - 1).min() if not benchmark.empty else 0

    print("\n" + "=" * 70)
    print("FAA PERFORMANCE SUMMARY")
    print("=" * 70)
    print(f"Period:          {equity.index[0].date()} → {equity.index[-1].date()}")
    print(f"Final Value:     {equity.iloc[-1]:.2f}x")
    print(f"CAGR:            {cagr:6.2%}")
    print(f"Max Drawdown:    {maxdd:6.2%}")
    print("-" * 40)
    print(f"SPY CAGR:        {spy_cagr:6.2%}")
    print(f"SPY MaxDD:       {spy_maxdd:6.2%}")
    print("=" * 70)

    # HAA-style plot
    plot_faa_dashboard(equity, benchmark, daily_rets, res.B, label="FAA")


if __name__ == "__main__":
    main()
