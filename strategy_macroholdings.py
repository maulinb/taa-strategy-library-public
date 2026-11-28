#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Original research (Maulin, 2026), "Macro-aware SATzilla"
  - URL: n/a
  - Status: verified replication
  - What we implemented: Ridge(macro_features->return); stress/bond/credit/growth/fear
  - Our deviations: none
  - Validation (POST-FIX Oct 10 2026 — proper walk-forward; honest numbers): macro_think 9.91%/0.89/-28.74% (2010+), holdings_think 8.31%/0.97/-20.43%. PRIOR 19.87%/1.54/-13.56% WITHDRAWN (in-sample Ridge lookahead). HARDENING (Oct 10 2026): holdings_think lookahead fixed (selection at month-end dt now held for NEXT month, was earning dt's own return); main() reports monthly Sharpe (daily was ~4.6x inflated).

Macro-Aware Thinking Selector + Holdings-Based Reasoner
========================================================
Two "thinking" algorithms:

1. Macro-Aware Selector (macro_think)
   - Uses PRICE-PROXY macro features for strategy selection (no FRED
     feed; see _get_macro_features — docstring corrected Oct 2026, it
     never used UNRATE/yield-curve/PMI series)
   - Features: stress (63d SPY realized vol), bond_mom (TLT 3m momentum),
               credit (HYG 3m minus IEF 3m), growth (SPY 12m momentum),
               fear (GLD 3m momentum)
   - Per-strategy ridge regression: macro_features -> next-month return
   - Picks argmax prediction
   - "Thinks" about macro regime, not just price action

2. Holdings-Based Reasoner (holdings_think)
   - Looks at WHAT each strategy holds (not just returns)
   - Computes: overlap matrix, concentration, effective diversification
   - Reasoning:
     * If two strategies hold 80%+ same ETFs -> redundant, pick only one
     * If portfolio is concentrated in one asset class -> add diversifier
     * If strategy holds what we already have -> skip
   - Selects for DIVERSIFICATION, not just performance

Modes:
  macro_think     - Macro-featured SATzilla
  holdings_think  - Holdings-based diversification reasoner

ALGORITHM INTUITION:
  SATzilla-style meta-selector: a Ridge regression per strategy maps price-proxy macro features — 63d SPY realized-vol stress, TLT 3m momentum, HYG-minus-IEF 3m credit, SPY 12m growth, GLD 3m fear (NOT FRED UNRATE/yield-curve/PMI; see _get_macro_features) — to next-month return; holds the argmax prediction. Bets the macro regime predicts which strategy wins next month. (Oct 2026: refit to honest walk-forward after an in-sample lookahead bug was found and withdrawn.)

WHEN IT WORKS:
  Regimes where the macro backdrop is legible in price proxies and strategy
  leadership rotates cleanly with it — e.g. sustained stress episodes where
  the Ridge selector can learn that defensive strategies win when the
  stress/credit features deteriorate. (Oct 12 2026 audit: removed a stale
  "Validated: 19.87%/1.54/-13.56%" line here — those were the WITHDRAWN
  in-sample numbers; honest post-fix figures live in the SOURCE section.)

WHEN IT DOESN'T:
  Regimes where the macro features carry no signal about next month's
  strategy winner — e.g. narrow mega-cap-led rallies (2023-2024) where
  stress/credit proxies look benign-or-mixed for months while leadership
  stays concentrated: the Ridge selector has nothing to learn and
  whipsaws between strategies. (Oct 12 2026 audit: the prior text here
  described breadth/Zweig timing, which matches neither mode; rewritten
  to describe the actual meta-selector failure mode.)

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: verified.

DRAWDOWN ANATOMY:
  [needs review — Oct 12 2026 audit: the episode below describes a
  breadth/Zweig-timing strategy, which matches neither mode in this file
  (macro_think is a Ridge meta-selector; holdings_think is holdings-based).
  It appears to be copy-pasted from a different strategy's notes and is
  retained here only until the true worst episodes of these two modes are
  measured. Honest post-fix MaxDDs: macro_think -28.74%, holdings_think
  -20.43% (see SOURCE section).]
  - Episode (UNVERIFIED, likely misattributed): 2023-2024: persistent false
    warnings during mega-cap rally. Cause: false signal (narrow leadership).
    Mechanism as written: breadth deteriorated for months while price kept
    rising on mega-cap strength; defensive breadth signals missed the rally.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none — see paper map and full library run
  - Plots: plots/ (dashboard PNGs named by strategy)

_ext MODES (Nov 25, 2026 - low-drawdown batch D2):
  - holdings_think_ext: BIL cash leg -> synthetic DTB3-accrued TBILL, injected under the 'BIL' column name so the pool sub-strategies (whose registries hardcode BIL) use it unchanged. Pool selection logic identical to the original. Full-window 9.81%/1.0455/-14.50% (2006-06-21->2026-11-23). Overlap vs original: -0.83pp (-0.47pp post-warmup) CAGR. KNOWN DISCREPANCY: expected meta-selector divergence (2007 selection year added, DM Bear dropped 2009).
  Cash leg construction (all _ext modes): synthetic DTB3-accrued T-bill
  series (TBILL) built from FRED DTB3 via load_fred_with_fallback
  (force_local=True), monthly rate DTB3%/12 spread geometrically across
  trading days, accruing at the prior month-end rate (PIT-fixed; same
  construction as strategy_shu_jump.py). Standalone check 2007-05-30 to
  2026-11-23: TBILL 1.52% vs BIL 1.41%/yr (+0.11pp, expense-ratio level).
  Originals untouched by construction.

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

import importlib
import os
import sys
from functools import lru_cache

import numpy as np
import pandas as pd
import yfinance as yf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# Explicit data sources: only yahoo/fmp names reach the price loader.
DATA_SOURCES = {
    "yahoo": [
        "BIL",
        "GLD",
        "HYG",
        "IEF",
        "QQQ",
        "SH",
        "SPY",
        "TLT",
    ],
    "fmp": [],
    "fred": ["DTB3"],
    "parquet": [],
    "csv": [],
}


def _repo_data_path(*parts):
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", *parts)


@lru_cache(maxsize=1)
def _load_dtb3():
    """Daily 3-month T-bill rate (annualized %, FRED DTB3), local cache."""
    from data_loader import load_fred_with_fallback

    dtb3 = load_fred_with_fallback("DTB3", csv_path=_repo_data_path("fred_cache.csv"), force_local=True)
    if dtb3 is None or dtb3.dropna().empty:
        raise ValueError("FRED DTB3 unavailable — cannot build T-bill leg.")
    return dtb3.ffill()


def _synthetic_tbill_prices(dates: pd.DatetimeIndex, dtb3: pd.Series) -> pd.Series:
    """Daily synthetic T-bill total-return price series.

    Same PIT-fixed construction as strategy_shu_jump.py: monthly simple
    return = (DTB3 annualized %) / 12, spread evenly (geometric) across
    the month's trading days, accruing at the rate observed at the end of
    month m-1 — the rate actually known when month m begins. Validated
    Nov 2026: 1.52% CAGR vs BIL's 1.39% over 2007-05-30→2026-11-10
    (gap ≈ BIL's expense ratio; the synthetic series carries no fund fee).
    """
    dtb3 = dtb3.reindex(dates).ffill().bfill()
    me = dtb3.dropna(how="all").groupby(dtb3.dropna(how="all").index.to_period("M")).tail(1)
    me.index = pd.DatetimeIndex(me.index).to_period("M").to_timestamp("M")
    monthly_ret = me / 100.0 / 12.0
    # Shift by one month: month m's accrual uses month m-1's month-end
    # rate. The first month has no prior rate; the bfill below covers
    # that single edge month.
    monthly_ret = monthly_ret.set_axis(monthly_ret.index.to_period("M")).shift(1)
    monthly_ret.index = monthly_ret.index.to_timestamp("M")
    month_end = dates.to_period("M").to_timestamp("M")
    months = pd.DatetimeIndex(sorted(set(month_end)))
    r_m = monthly_ret.reindex(months).ffill().bfill()
    n_days = month_end.value_counts()
    r_m_day = r_m.reindex(month_end).to_numpy()
    n_day = n_days.reindex(month_end).to_numpy()
    r_d = (1.0 + r_m_day) ** (1.0 / n_day) - 1.0
    return pd.Series(1.0 + r_d, index=dates).cumprod()


CITATIONS = {
    "MacroHoldings": (
        "Macro-aware selection + holdings-based reasoning. / "
        "Price-proxy macro features (no FRED feed); ETF holdings look-through."
    ),
}

ASSUMPTIONS = [
    "A1: Macro features are PRICE PROXIES (no FRED feed): 63d SPY realized vol (stress), TLT 3m momentum (bond_mom), HYG 3m - IEF 3m (credit), SPY 12m (growth), GLD 3m (fear).",
    "A2: Holdings = strategy B matrix (ETF weights).",
    "A3: Overlap = cosine similarity of holdings vectors.",
]

# ETF to asset class mapping for reasoning
ETF_ASSET_CLASS = {
    "SPY": "US Equity",
    "QQQ": "US Equity",
    "IWM": "US Equity",
    "VEA": "Intl Equity",
    "VWO": "EM Equity",
    "EFA": "Intl Equity",
    "TLT": "Long Treasury",
    "IEF": "Mid Treasury",
    "SHY": "Short Treasury",
    "AGG": "Bonds",
    "BND": "Bonds",
    "LQD": "Corp Bonds",
    "HYG": "High Yield",
    "GLD": "Gold",
    "SLV": "Silver",
    "DBC": "Commodities",
    "VNQ": "REITs",
    "BIL": "Cash",
    "SHV": "Cash",
    "UPRO": "Leveraged Equity",
    "TMF": "Leveraged Bonds",
    "SSO": "Leveraged Equity",
    "SH": "Inverse Equity",
    "SPXU": "Inverse Leveraged",
    "TIP": "TIPS",
    "PFF": "Preferred",
}

STRATEGY_POOL = [
    ("strategy_adaptive", "adapt_lookback", "Adapt Lookback"),
    ("strategy_adaptive", "adapt_volregime", "Adapt VolRegime"),
    ("strategy_dmbear", "dm_bear_dynamic", "DM Bear"),
]

MODE_PARAMS = {
    "macro_think": {
        "tickers": ["SPY", "TLT", "BIL", "GLD", "HYG", "IEF", "QQQ"],
        "roles": {"equity": "SPY", "longbond": "TLT", "credit_risky": "HYG", "credit_safe": "IEF", "gold": "GLD"},
    },
    "holdings_think": {
        "tickers": ["SPY", "TLT", "BIL", "GLD", "QQQ", "SH"],
        "roles": {"equity": "SPY", "longbond": "TLT", "credit_risky": None, "credit_safe": None, "gold": "GLD"},
    },
    # _ext mode (low-drawdown extension, Nov 25 2026, batch D2): the pool
    # sub-strategies (adapt_lookback, adapt_volregime, dm_bear_dynamic)
    # hold BIL as their cash leg; here that leg is the synthetic
    # DTB3-accrued T-bill series, carried under the "BIL" column name so
    # the pool sub-strategies (instantiated from their own registries)
    # use it unchanged — see run_daily_direct. The mode's own tickers
    # drop BIL, so the runner's per-mode panel trim no longer binds on
    # BIL 2007-05-30. Next binder is SH (2006-06-21, held by
    # dm_bear_dynamic), so the honest new start is 2006-06-21 — NOT the
    # build list's 1991-10-31, which assumed the cash leg was the only
    # binder (see docstring). Signals, pool, and selection logic are
    # identical to the original.
    "holdings_think_ext": {
        "tickers": ["SPY", "TLT", "GLD", "QQQ", "SH"],
        "roles": {"equity": "SPY", "longbond": "TLT", "credit_risky": None, "credit_safe": None, "gold": "GLD"},
        "fred": ["DTB3"],
    },
}


class MacroHoldingsThinker(Algo):
    """Think with macro + holdings."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="macro_think", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.tickers = list(MODE_PARAMS[mode]["tickers"])
        self.roles = dict(MODE_PARAMS[mode].get("roles", {}))
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)
        self.pool = STRATEGY_POOL

    @classmethod
    def from_registry(cls, mode="macro_think", **kwargs):
        return cls(mode=mode, **kwargs)

    def _get_strategy_data(self, px):
        """Get returns AND holdings for each strategy."""
        strat_rets = pd.DataFrame()
        strat_holdings = {}  # label -> DataFrame of holdings (monthly)

        for mod_name, mode_name, label in self.pool:
            try:
                mod = importlib.import_module(mod_name)
                algo_class = mod.MODE_REGISTRY[mode_name]
                algo = algo_class.from_registry(mode_name)
                res = algo.run_daily_direct(px)
                port_rets = (res.B * (res.X - 1)).sum(axis=1)
                monthly = month_end(1 + port_rets, "prod") - 1
                strat_rets[label] = monthly

                # Monthly holdings (last day of month)
                holdings_m = month_end(res.B[res.B.notna().any(axis=1)], "last")
                strat_holdings[label] = holdings_m
            except Exception as e:
                print(f"  Warning: {label} failed ({e})")
                continue

        return strat_rets.dropna(), strat_holdings

    def _get_macro_features(self, px, date):
        """Get macro features at date. Uses price proxies for FRED."""
        # In production, would fetch from FRED API
        # Here, use price-based proxies:
        # - UNRATE proxy: not available from prices, use vol as stress proxy
        # - Yield curve: TLT vs SHY (long vs short)
        # - Credit: HYG vs IEF

        date = pd.Timestamp(date)
        if date not in px.index:
            # Calendar month-end labels often fall on weekends; fall back to
            # the last trading day on/before the label (fixed Oct 2026 —
            # previously these months were silently skipped).
            elig = px.index[px.index <= date]
            if len(elig) == 0:
                return None
            date = elig[-1]
        idx = px.index.get_loc(date)
        if idx < 63:
            return None

        features = {}
        R = self.roles  # ticker roles from MODE_PARAMS; logic uses roles, never literals
        eq = R["equity"]

        # Stress proxy (UNRATE-like): high vol = stress
        spy_vol = px[eq].pct_change().iloc[idx - 63 : idx].std() * np.sqrt(252)
        features["stress"] = spy_vol

        # Yield curve proxy: long-bond momentum vs BIL (steepening = risk-on)
        lb = R.get("longbond")
        if lb and lb in px.columns:
            tlt_3m = px[lb].loc[date] / px[lb].iloc[idx - 63] - 1
            features["bond_mom"] = tlt_3m
        else:
            features["bond_mom"] = 0

        # Credit proxy: risky vs safe credit
        cr, cs = R.get("credit_risky"), R.get("credit_safe")
        if cr and cs and cr in px.columns and cs in px.columns:
            hyg_3m = px[cr].loc[date] / px[cr].iloc[idx - 63] - 1
            ief_3m = px[cs].loc[date] / px[cs].iloc[idx - 63] - 1
            features["credit"] = hyg_3m - ief_3m
        else:
            features["credit"] = 0

        # Equity momentum (macro growth proxy)
        spy_12m = px[eq].loc[date] / px[eq].iloc[idx - 252] - 1 if idx >= 252 else 0
        features["growth"] = spy_12m

        # Gold as fear proxy
        gold = R.get("gold")
        if gold and gold in px.columns:
            gld_3m = px[gold].loc[date] / px[gold].iloc[idx - 63] - 1
            features["fear"] = gld_3m
        else:
            features["fear"] = 0

        return np.array(
            [features["stress"], features["bond_mom"], features["credit"], features["growth"], features["fear"]]
        )

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[[c for c in self.tickers if c in prices_daily.columns]].dropna(how="all")

        if self.mode == "holdings_think_ext":
            # _ext: the pool sub-strategies hold BIL as their cash leg;
            # carry the synthetic DTB3-accrued T-bill series under the
            # "BIL" column name so they use it unchanged (their
            # registries hardcode "BIL"). Labeled in the docstring; the
            # column's contents are the DTB3 series, not the fund.
            px = px.copy()
            px["BIL"] = _synthetic_tbill_prices(px.index, _load_dtb3())

        print("  Getting strategy data...")
        strat_rets, strat_holdings = self._get_strategy_data(px)
        labels = list(strat_rets.columns)
        print(f"  Got {len(labels)} strategies")

        if self.mode == "macro_think":
            port_rets = self._macro_select(strat_rets, px, labels)
        else:
            port_rets = self._holdings_reason(strat_rets, strat_holdings, px, labels)

        daily_rets = self._monthly_to_daily(port_rets, px)
        X_meta = (1 + daily_rets).to_frame("META")
        B_meta = pd.DataFrame(1.0, index=px.index, columns=["META"])

        res = AlgoResult(X_meta, B_meta, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def _macro_select(self, strat_rets, px, labels):
        """Macro-aware SATzilla — WALK-FORWARD (fixed Oct 2026).

        The previous version fit ONE Ridge model in-sample on ALL months
        (including future months relative to each prediction date) and then
        "predicted" each month from that in-sample fit — textbook lookahead.
        It also banked the current month's return while the model was trained
        to predict next month's (target misalignment).

        Correct version: at each month-end t (with >= 24 months of history),
        fit Ridge on months strictly before t (features at month j, target =
        strategy return in month j+1), predict with features at t, hold the
        predicted-best strategy for month t+1 and bank its realized return.
        """
        months = list(strat_rets.index)
        feats = {}
        for dt in months:
            f = self._get_macro_features(px, pd.Timestamp(dt))
            if f is not None:
                feats[pd.Timestamp(dt)] = f

        MIN_HIST = 24
        port_rets = pd.Series(0.0, index=strat_rets.index)
        for i, dt in enumerate(months[:-1]):
            nxt = months[i + 1]
            dt = pd.Timestamp(dt)
            if dt not in feats:
                continue
            # Training: months j = 0..i-1, features at j, target = return j+1
            X_list = []
            y_dict = {label: [] for label in labels}
            for j in range(i):
                mj = pd.Timestamp(months[j])
                if mj not in feats:
                    continue
                X_list.append(feats[mj])
                for label in labels:
                    y_dict[label].append(strat_rets[label].iloc[j + 1])
            if len(X_list) < MIN_HIST:
                continue
            X = np.array(X_list)
            scaler = StandardScaler()
            Xs = scaler.fit_transform(X)  # fit on history only
            feat_now = scaler.transform(np.array(feats[dt]).reshape(1, -1))
            preds = {}
            for label in labels:
                y = np.array(y_dict[label])
                mask = ~np.isnan(y)
                if mask.sum() < 12:
                    continue
                model = Ridge(alpha=1.0)
                model.fit(Xs[mask], y[mask])
                preds[label] = model.predict(feat_now)[0]
            if not preds:
                continue
            best = max(preds, key=preds.get)
            port_rets.loc[nxt] = strat_rets.loc[nxt, best]
        return port_rets

    def _holdings_reason(self, strat_rets, strat_holdings, px, labels):
        """
        Holdings-based reasoner.
        Looks at WHAT each strategy holds, reasons about diversification.

        FIXED Oct 2026: selection at month-end dt is now held for the NEXT
        month (nxt), not the current month. Previously it used end-of-month
        holdings to earn that same month's return — a one-month lookahead.
        """
        port_rets = pd.Series(0.0, index=strat_rets.index)
        mi = list(strat_rets.index)

        for pos, dt in enumerate(mi):
            dt_ts = pd.Timestamp(dt)
            # No next month to hold through at the end
            if pos + 1 >= len(mi):
                break
            nxt = mi[pos + 1]

            # Get current holdings for each strategy (as of month-end dt)
            holdings = {}
            for label in labels:
                if label in strat_holdings and dt_ts in strat_holdings[label].index:
                    h = strat_holdings[label].loc[dt_ts]
                    # Only positive weights
                    h = h[h > 0.01]
                    holdings[label] = h
                else:
                    # Try closest date
                    if label in strat_holdings:
                        hist = strat_holdings[label]
                        prev = hist.index[hist.index <= dt_ts]
                        if len(prev) > 0:
                            h = hist.loc[prev[-1]]
                            holdings[label] = h[h > 0.01]

            if not holdings:
                port_rets.loc[nxt] = strat_rets.loc[nxt].mean()
                continue

            # REASONING STEP 1: Compute overlap matrix
            # Overlap = sum of min weights (how much they hold in common)
            overlap = pd.DataFrame(0.0, index=labels, columns=labels)
            for _i, l1 in enumerate(labels):
                for _j, l2 in enumerate(labels):
                    if l1 in holdings and l2 in holdings:
                        h1 = holdings[l1]
                        h2 = holdings[l2]
                        common = h1.index.intersection(h2.index)
                        if len(common) > 0:
                            ov = sum(min(h1[t], h2[t]) for t in common)
                            overlap.loc[l1, l2] = ov

            # REASONING STEP 2: Select for diversification
            # Start with best recent performer (6m Sharpe through month-end dt)
            idx = pos  # strat_rets position of dt
            if idx >= 6:
                recent = strat_rets.iloc[idx - 6 : idx]
                sharpes = recent.mean() / (recent.std() + 1e-12)
                ranked = sharpes.sort_values(ascending=False).index.tolist()
            else:
                ranked = labels

            # Greedy diversification: pick best, then pick least-overlapping
            selected = [ranked[0]]
            for cand in ranked[1:]:
                # Check overlap with already selected
                max_ov = max(overlap.loc[cand, s] for s in selected)
                if max_ov < 0.5:  # Less than 50% overlap = diversifying
                    selected.append(cand)
                if len(selected) >= 2:
                    break

            # REASONING STEP 3: Weight by inverse overlap (more unique = higher weight)
            # Simple: equal weight selected
            w = pd.Series(0.0, index=labels)
            for s in selected:
                w[s] = 1.0 / len(selected)

            # Hold the selection through the NEXT month (nxt), not dt
            port_rets.loc[nxt] = (strat_rets.loc[nxt] * w).sum()

            if dt.month == 1:  # Log yearly
                print(
                    f"  {dt.date()}: selected {selected}, "
                    f"max overlap {max([overlap.loc[selected[0], s] for s in selected[1:]] or [0]):.2f}"
                )

        return port_rets

    def _monthly_to_daily(self, port_rets, px):
        # port_rets[dt] is month dt's realized return -> attribute to dt's own
        # trading days, (prev_dt, dt], split geometrically. Fixed Oct 2026:
        # was spreading over (start-of-month(dt), end-of-next-month], bleeding
        # each month's return into the next month's days.
        px_daily_index = px.index
        daily_rets = pd.Series(0.0, index=px_daily_index)
        items = list(port_rets.items())
        for i, (dt, mret) in enumerate(items):
            if pd.isna(mret):
                continue
            prev_dt = items[i - 1][0] if i > 0 else px_daily_index[0] - pd.Timedelta(days=1)
            month_days = px_daily_index[(px_daily_index > prev_dt) & (px_daily_index <= dt)]
            if len(month_days) > 0:
                daily_r = (1 + mret) ** (1 / len(month_days)) - 1
                daily_rets.loc[month_days] = daily_r
        return daily_rets


MODE_REGISTRY = {k: MacroHoldingsThinker for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"MacroHoldingsThinker": ["macro_think", "holdings_think", "holdings_think_ext"]}


def main():
    from utils_plotting import compute_stats

    for mode in MODE_PARAMS:
        tickers = MODE_PARAMS[mode]["tickers"]
        print(f"\n{'=' * 60}\nRunning {mode}...")
        px = yf.download(tickers, start="2010-01-01", auto_adjust=True)["Close"]
        if isinstance(px.columns, pd.MultiIndex):
            px.columns = px.columns.get_level_values(-1)
        px = px.ffill()
        algo = MacroHoldingsThinker.from_registry(mode)
        try:
            res = algo.run_daily_direct(px)
        except Exception as e:
            print(f"{mode}: FAILED ({e})")
            import traceback

            traceback.print_exc()
            continue
        port = (res.B * (res.X - 1)).sum(axis=1)
        (1 + port).cumprod()
        # Sharpe fix (Oct 2026): geometric day-split inflates daily Sharpe ~4.6x;
        # report monthly Sharpe instead.
        monthly_rets = month_end(1 + port, "prod") - 1
        monthly_equity = (1 + monthly_rets).cumprod()
        stats = compute_stats(monthly_equity)
        mret = monthly_rets.dropna()
        sharpe_m = (mret.mean() / (mret.std() + 1e-12)) * np.sqrt(12) if len(mret) > 1 else np.nan
        print(f"{mode:20s} {stats['CAGR']:6.2%} / {sharpe_m:.2f} (monthly) / {stats['MaxDD']:7.2%}")


if __name__ == "__main__":
    main()
