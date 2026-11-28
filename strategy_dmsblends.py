#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Dual Momentum Systems (2026), "DMS Permanent Portfolio"
  - URL: https://dualmomentumsystems.com/strategies/permanent-portfolio-dms
  - Saved: docs/literature/web/dmsblends-dualmomentum/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Status: verified replication
  - What we implemented: 12.5% CLSE / 12.5% HFGM / 25% SGOL / 25% DBMF / 25% CAOS; annual rebalance + 15%/35% quadrant bands
  - Our deviations: Mode named permpor_dms; HFGM inception 2025 constrains window
  - Validation: Ours: 20.96% CAGR / 1.90 Sharpe / -7.08% MaxDD (2025-05-01 to 2026-10-09) vs DMS 10.0% / -10.9% (1980-2026, proxy histories); window too short for source validation
  - 2026-10-12 fix (audit): _run_component_daily_returns now applies
    shift(1) uniformly — every component run_daily_direct is Convention A
    (B_d[t] = weights decided at close t, unshifted), so the synthetic
    component price legs all carry the 1-day execution lag. Previously
    the workstream's batch 1/3 removed inner shifts from Triad++ and
    PermPort but this consumer was missed, giving those legs 1-day
    lookahead. Before -> after, yfinance: quietcompounding
    22.41%/2.11/-9.14% -> 22.46%/2.11/-9.14% (2023-10-31->2026-10-12);
    lowkey 26.36%/2.60/-6.59% -> 26.42%/2.61/-6.59% (2025-04-30->
    2026-10-12). Tiny — one day of execution on monthly-signal legs.
  - 2026-10-12: execution timing standardized to Convention A (t+1; signal on last tradable day). Figures above pre-date the fix -- re-run before quoting.
  - 2026-11-14 (#6, SHORT-HISTORY flag + QC panel-trim fix):
    _DMSBlendBase now overrides prepare_panel to return the panel
    untrimmed — the default trim on the module's 28-ticker panel
    (incl. HFGM, which quietcompounding never holds) started the
    panel at 2025-04-15 and truncated quietcompounding's runner
    window to 2025-11-28 (238 days) instead of its true 2023-10-31
    start. Runner trial, frozen Nov 10, 2026 snapshot, before ->
    after: quietcompounding 11.67%/1.21/-7.17% (2025-11-28->
    2026-11-10) -> 19.82%/1.86/-9.28% (2023-10-31->2026-11-10);
    lowkey and permpor_dms UNCHANGED (20.52%/1.98/-6.78% and
    15.73%/1.46/-7.08%, 2025-04-30->2026-11-10). Catalyst's warmup
    guard was also fixed (see strategy_dmscatalyst.py) — it changes
    Catalyst's first 7 months in the blends and standalone.
    SHORT HISTORY (all three modes): Sharpe not meaningful —
    permpor_dms window 2025-04-30->2026-11-10 (19 months), Sharpe
    1.46, SE ~ 1.40; lowkey same window, Sharpe 1.98, SE ~ 1.67;
    quietcompounding window 2023-10-31->2026-11-10 (37 months),
    Sharpe 1.86, SE ~ 0.95 (all 95% CIs include zero);
    bull-market-only windows, no stress episode; not comparable to
    DMS's 1980-2026 proxy-history figures.

Created on Oct 9 2026

@author: maulin

DMS BLENDED PORTFOLIOS — Randy Harris / Dual Momentum Systems
---------------------------------------------------------------
Three related implementations:

1. DMSPermanentPortfolio ("permpor_dms")
   Modernized Harry Browne Permanent Portfolio. Four equal quadrants:
     Prosperity  CLSE 12.5% + HFGM 12.5%
     Inflation  SGOL 25%
     Recession  DBMF 25%
     Crisis     CAOS 25%
   Rebalance once a year + when any quadrant drifts below 15% or
   above 35%. No signals.
   DMS reports (Jan 1980 -> Oct 2026): 10.0% / -10.9% / MAR 0.92.
   https://dualmomentumsystems.com/strategies/permanent-portfolio-dms

2. DMSQuietCompounding ("quietcompounding")
   25% each of Carrier / Catalyst / GPMv / Triad (base, unleveraged).
   Resets to 25/25/25/25 each January; block weights drift between.
   DMS reports (May 2003 -> Oct 2026): 15.6% / -7.2% / UPI 6.33.
   https://dualmomentumsystems.com/strategies/quiet-compounding

3. DMSLowkey ("lowkey")
   60% Carrier + 40% Permanent Portfolio DMS. Resets to 60/40 each
   January; drift between.
   DMS reports (Jan 1997 -> Oct 2026): 12.0% / -10.0% / UPI 3.60.
   https://dualmomentumsystems.com/strategies/lowkey

CITATIONS:
  - Dual Momentum Systems strategy pages (all linked above).

ASSUMPTIONS / NOTES:
  - A1: blends run component algos internally; each component is a
    synthetic asset in the top-level AlgoResult. Top-level weights
    reset each January and drift between (per DMS).
  - A2: blend window = intersection of component active windows
    (Carrier/Catalyst constrained by CLSE/CAOS inception).
  - A3: PermPortDMS 15%/35% drift bands implemented; DMS notes they
    never fired in their history.
  - A4: real-ETF windows only; DMS's longer histories use proxies.

ALGORITHM INTUITION:
  Bets that ranking assets by recent momentum and holding the top-N captures persistent leadership while diversifying across imperfectly correlated winners. Cross-sectional comparison is inherently whipsaw-resistant — you're always holding something, just rotating which.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without binary in/out timing risk. Lower drawdowns than single-asset timing because the basket diversifies. Validated: Ours: 21.96% CAGR / 2.04 Sharpe / -9.19% MaxDD (2023-12-01 to 2026-10-09) vs DMS 15.6% / -7.2% / UPI 6.33 (2003-2026, proxy histories)

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (2008 late, 2020 March) — ranking can't help when all candidates are negative; relies on the cash filter which may trigger late. Also underperforms concentrated bets in strong single-asset trends.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Component warmups (esp. Catalyst 8m) constrain start; base/unleveraged mode Replication status: verified. Key parameters from source: 25%, 25%, 25%, 25%.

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

import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "CAOS",
        "CLSE",
        "DBMF",
        "EDV",
        "HFGM",
        "IEF",
        "IWB",
        "IWS",
        "OTCFX",
        "PDBC",
        "PRNEX",
        "QQQ",
        "SGOL",
        "SSO",
        "UPRO",
        "VBMFX",
        "VEURX",
        "VFINX",
        "VFISX",
        "VFITX",
        "VGPMX",
        "VGSIX",
        "VIMSX",
        "VPACX",
        "VUSTX",
        "VWEHX",
        "VXUS",
        "XLE",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# MODE REGISTRY
# ============================================================
DMSBLEND_MODE_REGISTRY = {
    "permpor_dms": {
        "label": "DMS Permanent Portfolio (modernized Browne)",
        "citation": (
            "Dual Momentum Systems; CLSE 12.5%/HFGM 12.5%/SGOL 25%/DBMF 25%/CAOS 25%; annual + 15/35 drift bands"
        ),
    },
    "quietcompounding": {
        "label": "DMS Quiet Compounding (25% Carrier/Catalyst/GPMv/Triad)",
        "citation": ("Dual Momentum Systems; 25% each base unleveraged; annual January rebalance"),
    },
    "lowkey": {
        "label": "DMS Lowkey (60% Carrier / 40% PermPort DMS)",
        "citation": ("Dual Momentum Systems; 60/40; annual January rebalance"),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "DMSLowkey": ["DMSLowkey"],
    "DMSPermanentPortfolio": ["DMSPermanentPortfolio"],
    "DMSQuietCompounding": ["DMSQuietCompounding"],
}


# ============================================================
# 1. DMS PERMANENT PORTFOLIO
# ============================================================
class DMSPermanentPortfolio(Algo):
    PRICE_TYPE = "absolute"

    TARGET = {"CLSE": 0.125, "HFGM": 0.125, "SGOL": 0.25, "DBMF": 0.25, "CAOS": 0.25}
    # Quadrant mapping for drift bands (prosperity = CLSE+HFGM).
    QUADRANTS = {"prosperity": ["CLSE", "HFGM"], "inflation": ["SGOL"], "recession": ["DBMF"], "crisis": ["CAOS"]}

    def __init__(self, mode="permpor_dms", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.investable = sorted(self.TARGET)
        self.all_assets = list(self.investable)

    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.all_assets]
        prices_m = px.dropna(how="all").groupby(px.dropna(how="all").index.to_period("M")).tail(1)
        mret = prices_m.pct_change().fillna(0.0)

        target = pd.Series(self.TARGET)
        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        holdings = None
        for date in prices_m.index:
            if holdings is None:
                holdings = target.copy()
            else:
                holdings = holdings * (1.0 + mret.loc[date])
                s = holdings.sum()
                holdings = holdings / s if s > 0 else target.copy()
                # Drift bands: any quadrant <15% or >35%.
                quad_w = {q: holdings[t].sum() for q, t in self.QUADRANTS.items()}
                if date.month == 1 or min(quad_w.values()) < 0.15 or max(quad_w.values()) > 0.35:
                    holdings = target.copy()
            B.loc[date] = holdings
        return B

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        Bm = self._compute_monthly_weights(prices_daily)
        first_active = (Bm.sum(axis=1) > 1e-12).idxmax()
        px = prices_daily[self.investable].loc[first_active:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        combined_index = Bm.index.union(px.index).sort_values()
        B_d = Bm.reindex(combined_index).ffill().reindex(px.index).fillna(0.0).reindex(columns=self.investable)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# BLEND HELPER
# ============================================================
def _run_component_daily_returns(algo, prices_daily: pd.DataFrame) -> pd.Series:
    """Daily returns of a component algo on the shared price frame.

    Convention A: every component's run_daily_direct returns B_d[t] =
    weights decided at close t, so the one-day execution lag is applied
    here via shift(1) — exactly as the library runner does. (Omitting
    the shift would let component signals earn the signal day's own
    return = 1-day lookahead inside the blend's synthetic prices;
    fixed 2026-10-12. This also repairs a regression from the timing
    workstream's batch 1/3, which removed the inner shifts from
    DMSTriadPlusPlus and DMSPermanentPortfolio but missed this consumer.)
    """
    ticks = _component_tickers(algo)
    sub = prices_daily[[c for c in ticks if c in prices_daily.columns]]
    res = algo.run(sub)
    r = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
    # Trim leading flat (pre-active) period.
    active = res.B.sum(axis=1) > 1e-12
    if active.any():
        r = r.loc[active.idxmax() :]
    return r


class _DMSBlendBase(Algo):
    PRICE_TYPE = "absolute"

    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        # Issue #6 (2026-11-14): return the panel UNTRIMMED. The default
        # trim (drop any row where ANY ticker is NaN) fires on the
        # module's 28-ticker panel — including HFGM, which
        # quietcompounding never holds — and starts the panel at HFGM's
        # inception (2025-04-15). The components compute rolling
        # indicators on full history (Triad 8m trend, Catalyst 8m SMA,
        # GPMv 12m momentum) and trim their own track records; trimming
        # BEFORE indicator computation destroys the warmup history and
        # truncated quietcompounding's runner window to 2025-11-28
        # (238 days) instead of its true 2023-10-31 start. The blend
        # already subsets to its own tickers and strips per blend in
        # run(), so no trim is needed here. lowkey/permpor_dms are
        # unaffected (their own strip already lands on HFGM 2025-04-15).
        return panel

    def run(self, S, n_jobs=1, log_progress=True):
        # Subset to this blend's own tickers BEFORE stripping, so an
        # unrelated ticker (e.g. HFGM for QC) can't truncate the window.
        keep = [c for c in self.investable if c in S.columns]
        S_clean, _ = self.strip_until_all_tickers_valid(S[keep])
        return self.run_daily_direct(S_clean)

    def _blend(self, prices_daily, components: dict, target_w: dict, initial_wealth=1.0):
        # 1) Component daily returns.
        comp_rets = {}
        for name, algo in components.items():
            comp_rets[name] = _run_component_daily_returns(algo, prices_daily)
        comp_rets = pd.DataFrame(comp_rets).dropna()
        names = list(comp_rets.columns)

        # 2) Synthetic prices; top-level monthly weights, Jan reset.
        comp_px = (1.0 + comp_rets).cumprod()
        comp_m = comp_px.dropna(how="all").groupby(comp_px.dropna(how="all").index.to_period("M")).tail(1)
        mret = comp_m.pct_change().fillna(0.0)

        target = pd.Series({n: target_w[n] for n in names})
        Bm = pd.DataFrame(0.0, index=comp_m.index, columns=names)
        holdings = None
        for date in comp_m.index:
            # Reset at December month-end so January starts at target
            # (Bm at Dec month-end forward-fills through January).
            if holdings is None or date.month == 12:
                holdings = target.copy()
            else:
                holdings = holdings * (1.0 + mret.loc[date])
                s = holdings.sum()
                holdings = holdings / s if s > 0 else target.copy()
            Bm.loc[date] = holdings

        first_active = (Bm.sum(axis=1) > 1e-12).idxmax()
        px = comp_px.loc[first_active:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        combined_index = Bm.index.union(px.index).sort_values()
        B_d = Bm.reindex(combined_index).ffill().reindex(px.index).fillna(0.0).reindex(columns=names)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res


def _component_tickers(algo):
    for attr in ("all_assets", "tickers", "investable"):
        if hasattr(algo, attr):
            return list(getattr(algo, attr))
    # Fallback: risk + safety universes.
    out = []
    for attr in ("risk_assets", "cp_assets", "offensive_assets", "defensive_assets"):
        if hasattr(algo, attr):
            out += list(getattr(algo, attr))
    return sorted(set(out))


class DMSQuietCompounding(_DMSBlendBase):
    def __init__(self, mode="quietcompounding", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        from strategy_dmscarrier import DMSCarrier
        from strategy_dmscatalyst import DMSCatalyst
        from strategy_dmstriadplusplus import DMSTriadPlusPlus
        from strategy_gpmv import GeneralizedProtectiveMomentumVariant

        self.components = {
            "Carrier": DMSCarrier.from_registry("carrier_base"),
            "Catalyst": DMSCatalyst.from_registry("catalyst_base"),
            "GPMv": GeneralizedProtectiveMomentumVariant(),
            "Triad": DMSTriadPlusPlus.from_registry("triad"),
        }
        self.target_w = {k: 0.25 for k in self.components}
        self.investable = sorted({t for a in self.components.values() for t in _component_tickers(a)})
        self.all_assets = list(self.investable)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        return self._blend(prices_daily, self.components, self.target_w, initial_wealth)


# ============================================================
# 3. DMS LOWKEY
# ============================================================
class DMSLowkey(_DMSBlendBase):
    def __init__(self, mode="lowkey", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        from strategy_dmscarrier import DMSCarrier

        self.components = {
            "Carrier": DMSCarrier.from_registry("carrier_base"),
            "PermPortDMS": DMSPermanentPortfolio(),
        }
        self.target_w = {"Carrier": 0.60, "PermPortDMS": 0.40}
        self.investable = sorted({t for a in self.components.values() for t in _component_tickers(a)})
        self.all_assets = list(self.investable)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        return self._blend(prices_daily, self.components, self.target_w, initial_wealth)


# ============================================================
# FACTORY
# ============================================================
def DMSBlend_from_registry(mode: str, **kwargs):
    key = mode.lower()
    if key == "permpor_dms":
        return DMSPermanentPortfolio(mode=key, **kwargs)
    if key == "quietcompounding":
        return DMSQuietCompounding(mode=key, **kwargs)
    if key == "lowkey":
        return DMSLowkey(mode=key, **kwargs)
    raise ValueError(f"Unknown DMS blend mode: {mode}")


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    tickers = sorted(
        {
            "IWB",
            "QQQ",
            "DBMF",
            "CLSE",
            "IEF",
            "XLE",
            "SGOL",
            "PDBC",
            "CAOS",
            "HFGM",
            "IWS",
            "VXUS",
            "EDV",
            "SSO",
            "UPRO",
            "VFINX",
            "OTCFX",
            "VIMSX",
            "VEURX",
            "VPACX",
            "VGSIX",
            "PRNEX",
            "VGPMX",
            "VWEHX",
            "VBMFX",
            "VUSTX",
            "VFITX",
            "VFISX",
        }
    )
    print(f"Downloading {len(tickers)} tickers...")
    prices = yf.download(tickers, start="2015-01-01", auto_adjust=True)["Close"]
    if isinstance(prices.columns, pd.MultiIndex):
        prices.columns = prices.columns.get_level_values(-1)
    prices = prices.ffill()

    for mode in ["permpor_dms", "quietcompounding", "lowkey"]:
        print(f"\n>>> Running: {mode}")
        algo = DMSBlend_from_registry(mode)
        res = algo.run(prices)
        # Convention A: _blend returns B_d[t] = weights decided at close t;
        # apply the runner's one-day execution lag here. (Omitting the
        # shift would let blend signals earn the signal day's own return =
        # 1-day lookahead; fixed 2026-10-12.)
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
        equity = (1 + rets).cumprod()
        first = (res.B.sum(axis=1) > 1e-12).idxmax()
        equity = equity.loc[first:]
        stats = compute_stats(equity)
        print(f"  window {equity.index[0].date()} -> {equity.index[-1].date()}")
        print(
            f"  CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | Vol: {stats['Vol']:.2%} | "
            f"$1 -> ${equity.iloc[-1]:.2f}"
        )


if __name__ == "__main__":
    main()
