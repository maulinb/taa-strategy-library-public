#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: BestFolio Research (2026), "Defensive Rotation (BestFolio card)"
  - URL: https://bestfolio.app/strategies/defensive-rotation
  - Status: verified replication
  - What we implemented: Ballast sleeves, no stocks; default = best of IEF/TIP/BIL by trailing 12m return; toward T-bills when falling.
  - Our deviations: defrot_default is the card's IEF/TIP/BIL winner.
    Six BestFolio ballast sleeves are modes in this file: five folded
    from the sandbox on 2026-11-10, plus the Defense First risk-off leg
    (defrot_defensefirst_riskoff), added 2026-11-14 for issue #69.
  - Validation: Ours 3.30%/0.62/-10.40% (2008-05-30→2026-11-13, runner
    row after the 2026-11-14 panel-trim fix) vs card: Card (w/ stand-ins):
    7.37% CAGR, -12.06% DD, 1974-2026; trailing 12m 1.09%
  - Validation (Defense First leg): Ours 4.96%/0.58/-15.23%
    (defrot_defensefirst_riskoff, 2008-06-02→2026-11-13, runner row
    after the 2026-11-14 panel-trim fix) vs blog 6.5%/-15.0%
    (2004+, stand-ins) and prior pre-code figure 4.91%/0.56/-17.04%
    (2008-06-02→2026-10-09). The frozen-panel 5.08%/0.66 figure is
    superseded by the runner row (same -15.23% MaxDD; CAGR/Sharpe
    differ on data vintage). Monthly weights are byte-identical to
    strategy_defensefirst.py's canonical signals with the SPY fallback
    mapped to BIL (223/223 months, max diff 0.0).
  - 2026-11-14 panel-trim fix: the runner's default panel trim bound
    on KMLM's Dec 2020 inception and truncated every mode's runner
    row to 2021-12-31 (trend7 2021-09-30). prepare_panel now returns
    the panel untrimmed and run() strips defrot_default to its own
    funds; all seven modes run their full 2008 window again (see the
    before/after table in the fix PR, branch fix/defrot-panel-trim).
  - 2026-10-13 audit fix (MINOR): removed the inner .shift(1) from
    run_daily_direct's B_d construction — combined with the library
    runner's own shift(1) it double-lagged every signal by one extra
    trading day. B_d is now Convention-A signal-date weights.
    Re-validate before quoting the figures above.

Created on Fri Oct  9 05:30:00 2026

@author: maulin

DEFENSIVE ROTATION — BestFolio Research (October 2026)
--------------------------------------------------------
A family of ballast sleeves with no stocks in them, built to sit next to a
portfolio at a fixed weight. Each variant holds defensive assets
(Treasuries, TIPS and T-bills, and in some variants gold, managed futures,
commodities or the dollar) by momentum or trend, and moves toward T-bills
when they fall.

Default variant (implemented here, fully specified on the card): at each
month-end hold 100% of whichever of IEF (intermediate Treasuries), TIP
(TIPS) or BIL (T-bills) had the highest trailing 12-month total return,
for the next month.

CITATIONS:
  - BestFolio Research, "Defensive Rotation" strategy card (published
    Oct 7, 2026): https://bestfolio.app/strategies/defensive-rotation
  - BestFolio Research, "Ballast: the right sleeve with no stocks in it
    depends on what sits next to it" (Oct 9, 2026) — 250 sleeves tested,
    7 published.
  - Card stats (with mutual-fund stand-ins back to 1974): 7.37% CAGR,
    -12.06% max drawdown, 1974-02-28 to 2026-10-08.

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT month
    (no lookahead).
  - defrot_default is unchanged. The five ballast modes are the sandbox
    sleeves, including that file's calendar-month labels on the ballast
    path only. The Defense First leg (added 2026-11-14, issue #69) uses
    last-trading-day month-ends — the canonical Defense First
    convention — because it was never in the sandbox and there is no
    sandbox track to match.
  - Real ETF data only (no synthetics): BIL starts May 2007, so the window
    begins there; the card's pre-2007 history uses stand-ins (IEF->VFITX,
    TIP->VIPSX/PRTNX).

ALGORITHM INTUITION:
  Bets that ranking assets by recent momentum and holding the top-N captures persistent leadership while diversifying across imperfectly correlated winners. Cross-sectional comparison is inherently whipsaw-resistant — you're always holding something, just rotating which.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without binary in/out timing risk. Lower drawdowns than single-asset timing because the basket diversifies. Validated: Ours 3.30%/0.62/-10.40% (2008-05-30→2026-11-13, runner row after the panel-trim fix) vs card: Card (w/ stand-ins): 7.37% CAGR, -12.06% DD, 1974-2026; trailing 12m 1.09%

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (2008 late, 2020 March) — ranking can't help when all candidates are negative; relies on the cash filter which may trigger late. Also underperforms concentrated bets in strong single-asset trends.

PAPER-UNIQUE ITEMS:
  defrot_default: IEF/TIP/BIL, 12-month winner, last trading day.
  Ballast modes (folded 2026-11-10, sandbox month-end labels kept so the
  sleeves match the sandbox track):
  - defrot_top2_6040: top two of IEF/TIP/BIL, 60/40
  - defrot_ief_or_bills_12m: 100% of IEF or BIL by 12-month return
  - defrot_haa_riskoff: 100% of IEF or BIL by 13612 momentum
  - defrot_ballast_701515: 70% of that IEF/BIL pick, 15% GLD, 15% managed futures
  - defrot_trend7: seven sleeves, each above its 10-month average or in BIL
  - defrot_defensefirst_riskoff: Carlson Defense First risk-off leg —
    rank TLT/GLD/DBC/UUP by the 13612 momentum score, 40/30/20/10 by
    rank; a slot whose asset scores below BIL's 13612 goes to BIL, not
    SPY (no stocks in ballast — paper-map deviation A2); last-trading-day
    month-ends (canonical convention, not the sandbox calendar labels).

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
  - Episode (defrot_defensefirst_riskoff, measured): Jul 2008 → Sep 2008, -15.23% (peak 2008-07-14, trough 2008-09-16), recovery Mar 2011
    Cause: GFC — commodities (DBC) collapsed with oil into the Lehman failure while the ranked leaders fell together.
    Mechanism: Cross-sectional momentum cannot help when the rank leaders fall together; the BIL hurdle only protects the slots whose momentum is already below T-bills — the 40% top slot stays invested in the falling leader. Monthly rebalance is too slow for a crash week.
    Recovery: 2.5-year grind back to the Jul 2008 peak (Mar 2011).
    Lesson: The hurdle is a slow filter, not crash insurance — in a correlated panic this leg behaves like its top-ranked asset. [observed]
  - Episode (defrot_defensefirst_riskoff, measured): Sep 2011 → Mar 2014, -14.62% (peak 2011-09-06, trough 2014-03-10), recovery Jul 2016
    Cause: Gold topped in Sep 2011 and fell for years; the leg kept rotating among gold/commodities on momentum that kept flipping.
    Mechanism: Grinding drawdown, not a crash — repeated small losses as leadership whipsawed between falling diversifiers; the BIL hurdle catches only the weakest slots each month.
    Recovery: Jul 2016 (nearly 5 years peak-to-recovery).
    Lesson: Momentum ranking in a multi-year bear in the diversifier complex produces a slow bleed; the drawdown is long even when it is shallow. [observed]
  - Episode (defrot_defensefirst_riskoff, measured): Jun 2022 → Oct 2023, -12.51% (peak 2022-06-09, trough 2023-10-05), recovery Aug 2024
    Cause: 2022-23 rate-hike regime — long duration (TLT) fell as the Fed hiked; the leg held TLT on momentum into the decline.
    Mechanism: Duration fell faster than the monthly rebalance could rotate out; the 40% top slot bled before momentum turned and the hurdle routed it to BIL. Calendar 2022 still ended +7.93% (H1 flight-to-safety gains), so the drawdown is invisible in the annual figure.
    Recovery: Aug 2024.
    Lesson: A monthly momentum rule cannot exit duration fast enough when the rate regime turns; the annual return hides the intra-period drawdown. [observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none — see paper map and full library run
  - Defense First leg: paper-map row 124 (runner 4.96%/0.58/-15.23%,
    2008-06-02→2026-11-13, after the panel-trim fix)
  - Panel-trim fix trial (2026-11-15): runner before/after table for all
    seven modes in the fix PR (branch fix/defrot-panel-trim); before:
    2021-12-31 starts (trend7 2021-09-30); after: 2008 starts.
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

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "DBC", "DBMF", "GLD", "IEF", "KMLM", "RYMFX", "TIP", "TLT", "UUP"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# Managed-futures stand-in chain for the ballast sleeves that hold an
# "mf" role. BestFolio's backtest uses BTOP50, then DBMF, then KMLM.
# BTOP50 has no public ticker. RYMFX x1.2 is the library stand-in for
# the index leg. Entries are (ticker, first_date, return_scale).
MF_CHAIN = [
    ("KMLM", "2020-12-02", 1.0),
    ("DBMF", "2019-05-08", 1.0),
    ("RYMFX", None, 1.2),
]

# ============================================================
# DEFENSIVE ROTATION MODE REGISTRY
# ============================================================
DEFROT_MODE_REGISTRY = {
    "defrot_default": {
        "label": "Defensive Rotation (default: IEF/TIP/BIL 12m momentum)",
        "funds": ["IEF", "TIP", "BIL"],
        "lookback_months": 12,
        "citation": (
            "BestFolio Research (Oct 2026): each month hold 100% of the "
            "fund with the highest trailing 12-month total return among "
            "IEF, TIP and BIL"
        ),
    },
    "defrot_top2_6040": {
        "label": "Top two of IEF/TIP/BIL by trailing 12m return, 60/40",
        "kind": "top2_6040",
        "lookback_months": 12,
        "tickers": {"bond": "IEF", "tips": "TIP", "bills": "BIL"},
    },
    "defrot_ief_or_bills_12m": {
        "label": "100% of IEF or BIL, whichever returned more over 12 months",
        "kind": "best_of",
        "lookback_months": 12,
        "tickers": {"bond": "IEF", "bills": "BIL"},
    },
    "defrot_haa_riskoff": {
        "label": "100% of IEF or BIL by the 13612 momentum score",
        "kind": "haa_riskoff",
        "lookback_months": 12,
        "tickers": {"bond": "IEF", "bills": "BIL"},
    },
    "defrot_ballast_701515": {
        "label": "70% IEF-or-BIL 12m pick, 15% gold, 15% managed futures",
        "kind": "ballast_701515",
        "lookback_months": 12,
        "tickers": {"bond": "IEF", "bills": "BIL", "gold": "GLD", "mf": "KMLM"},
    },
    "defrot_trend7": {
        "label": "Seven sleeves, each held only above its 10-month average",
        "kind": "trend7",
        "sma_months": 10,
        "lookback_months": 12,
        "tickers": {
            "bond_int": "IEF",
            "bond_long": "TLT",
            "tips": "TIP",
            "gold": "GLD",
            "mf": "KMLM",
            "commod": "DBC",
            "dollar": "UUP",
            "cash": "BIL",
        },
    },
    "defrot_defensefirst_riskoff": {
        "label": "Defense First risk-off leg: rank TLT/GLD/DBC/UUP by 13612, 40/30/20/10, below-BIL to BIL",
        "kind": "defensefirst_riskoff",
        "lookback_months": 12,
        "tickers": {
            "bond_long": "TLT",
            "gold": "GLD",
            "commod": "DBC",
            "dollar": "UUP",
            "cash": "BIL",
        },
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "DefensiveRotation": [
        "defrot_default",
        "defrot_top2_6040",
        "defrot_ief_or_bills_12m",
        "defrot_haa_riskoff",
        "defrot_ballast_701515",
        "defrot_trend7",
        "defrot_defensefirst_riskoff",
    ],
}


# ============================================================
# DEFENSIVE ROTATION
# ============================================================
class DefensiveRotation(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "DefensiveRotation":
        key = mode.lower()

        if key not in DEFROT_MODE_REGISTRY:
            raise ValueError(f"Unknown Defensive Rotation registry mode: {mode}")

        cfg = DEFROT_MODE_REGISTRY[key].copy()
        if key == "defrot_default":
            return DefensiveRotation(
                funds=kwargs.pop("funds", cfg["funds"]),
                lookback_months=kwargs.pop("lookback_months", cfg["lookback_months"]),
                mode=key,
                **kwargs,
            )
        tickers = dict(cfg["tickers"])
        return DefensiveRotation(
            funds=list(dict.fromkeys(tickers.values())),
            lookback_months=cfg.get("lookback_months", 12),
            mode=key,
            kind=cfg["kind"],
            tickers=tickers,
            sma_months=cfg.get("sma_months", 10),
        )

    def __init__(
        self,
        funds,
        lookback_months=12,
        mode="defrot_default",
        kind=None,
        tickers=None,
        sma_months=10,
        **kwargs,
    ):
        super().__init__(min_history_months=lookback_months + 1, **kwargs)

        self.funds = list(funds)
        self.lookback_months = int(lookback_months)
        self.mode = mode
        self.kind = kind
        self.tickers = dict(tickers) if tickers is not None else None
        self.sma_months = int(sma_months)

        if kind is None:
            self.investable = sorted(set(self.funds))
        else:
            self.investable = sorted(set(self.tickers.values()))
        self._start_date = None

    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        # Panel contract: FULL UNTRIMMED panel (compute-then-trim).
        # The default trim (drop any row where ANY ticker is NaN) fires
        # on the runner's module-wide panel — ticker discovery pulls all
        # ten DATA_SOURCES names (incl. KMLM, DBMF, RYMFX) into EVERY
        # mode's panel — and binds on KMLM's 2020-12-02 inception, so
        # every mode's runner row started 2021-12-31 (trend7 2021-09-30)
        # instead of its true 2008 start. The modes compute rolling
        # indicators on full history (12m momentum / 10m SMA / 13612)
        # and trim their own track records: _ballast_run strips to this
        # mode's own investable tickers (with the MF chain giving
        # ballast_701515 / trend7 full history via RYMFX), run() strips
        # defrot_default to its own funds, and each mode's valid-start
        # computation enforces its 13m/10m warmup. Trimming BEFORE
        # indicator computation destroys the warmup history and the
        # pre-2021 track record. Same pattern as strategy_cashtrigger /
        # _DMSBlendBase (#6). See docs/specs/strategy_defensiverotation.md §8.
        return panel

    # --------------------------------------------------------
    # BALLAST SLEEVES (folded from the sandbox; defrot_default
    # does not call these)
    # --------------------------------------------------------
    def _mf_series(self, prices_daily: pd.DataFrame) -> pd.Series:
        """Chained managed-futures price. NaN before the first real print."""
        idx = prices_daily.index
        seg = pd.Series(np.nan, index=idx)
        for ticker, start, scale in MF_CHAIN:
            if ticker not in prices_daily.columns:
                continue
            r = prices_daily[ticker].pct_change() * float(scale)
            if start is None:
                mask = seg.isna()
            else:
                mask = seg.isna() & (idx >= pd.Timestamp(start))
            seg[mask] = r[mask]
        px = (1.0 + seg.fillna(0.0)).cumprod()
        px[seg.isna()] = np.nan
        px.name = self.tickers.get("mf", "MF")
        return px

    def _with_mf_chain(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        out = prices_daily.copy()
        if self.tickers and "mf" in self.tickers:
            out[self.tickers["mf"]] = self._mf_series(prices_daily)
        return out

    def _ballast_valid_start(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        px = self._with_mf_chain(prices_daily)
        tickers = list(self.tickers.values())
        missing = [a for a in tickers if a not in px.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        me = px[tickers].resample("ME").last()
        need_13 = self.lookback_months + 1
        if self.kind == "trend7":
            req = {t: self.sma_months for t in tickers}
        elif self.kind == "ballast_701515":
            req = {
                self.tickers["bond"]: need_13,
                self.tickers["bills"]: need_13,
                self.tickers["gold"]: 1,
                self.tickers["mf"]: 1,
            }
        else:
            req = {t: need_13 for t in tickers}
        valid_dates = []
        for asset, need in req.items():
            s = me[asset].dropna()
            if len(s) < need:
                raise ValueError(f"{asset} has only {len(s)} monthly observations; at least {need} required.")
            valid_dates.append(s.index[need - 1])
        return max(valid_dates)

    def _defensefirst_monthly_weights(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        """Defense First risk-off leg (Carlson 2025), ballast variant.

        Rank TLT/GLD/DBC/UUP by the 13612 momentum score (equal-weighted
        average of 1/3/6/12-month total returns); allocate 40/30/20/10 by
        rank. A rank slot whose asset scores below BIL's 13612 score
        goes to BIL (paper-map deviation A2: below-hurdle to BIL, not
        SPY — no stocks in ballast). Strict < fails the hurdle;
        equality stays defensive. Ties break deterministically by
        ticker ascending (canonical spec §6).

        Month-ends are the LAST TRADING DAY of the month (canonical
        Defense First convention, groupby tail(1)) — NOT the sandbox
        calendar-ME labels the five folded ballast modes kept. This leg
        was never in the sandbox, so there is no sandbox track to match
        and no reason to inherit its calendar labels.
        """
        px = self._with_mf_chain(prices_daily)
        tickers = list(self.tickers.values())
        missing = [a for a in tickers if a not in px.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        prices_m = px[tickers].groupby(px.index.to_period("M")).tail(1)
        cols = sorted(set(tickers))
        score = (
            prices_m.pct_change(1) + prices_m.pct_change(3) + prices_m.pct_change(6) + prices_m.pct_change(12)
        ) / 4.0
        weights = pd.DataFrame(np.nan, index=prices_m.index, columns=cols)
        ranked_roles = ["bond_long", "gold", "commod", "dollar"]
        cash = self.tickers["cash"]
        tier_weights = (0.40, 0.30, 0.20, 0.10)
        for t in prices_m.index:
            s = score.loc[t]
            if s[tickers].isna().any():
                continue
            hurdle = s[cash]
            ranked = sorted(
                sorted(self.tickers[r] for r in ranked_roles),
                key=lambda a: s[a],
                reverse=True,
            )
            row = pd.Series(0.0, index=cols)
            for w, asset in zip(tier_weights, ranked, strict=True):
                dest = cash if s[asset] < hurdle else asset
                row[dest] += w
            weights.loc[t] = row
        valid = weights.dropna(how="all")
        if not valid.empty:
            sums = valid.sum(axis=1)
            bad = ~np.isclose(sums.values, 1.0, atol=1e-10)
            if bad.any():
                raise RuntimeError(
                    f"Defense First monthly weights do not sum to 1.0. First bad date: {valid.index[bad][0]}"
                )
        return weights

    def _ballast_monthly_weights(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        if self.kind == "defensefirst_riskoff":
            return self._defensefirst_monthly_weights(prices_daily)
        px = self._with_mf_chain(prices_daily)
        tickers = list(self.tickers.values())
        # Sandbox label: resample("ME") calendar month-end. Kept so the
        # folded sleeves match the sandbox weights. defrot_default does
        # not use this path.
        me = px[tickers].resample("ME").last()
        cols = sorted(set(tickers))
        mom12 = me.pct_change(self.lookback_months)
        if self.kind == "haa_riskoff":
            score = (me.pct_change(1) + me.pct_change(3) + me.pct_change(6) + mom12) / 4.0
        if self.kind == "trend7":
            sma = me.rolling(self.sma_months).mean()
        weights = pd.DataFrame(np.nan, index=me.index, columns=cols)
        bond = self.tickers.get("bond")
        bills = self.tickers.get("bills")
        for t in me.index:
            row = pd.Series(0.0, index=cols)
            if self.kind == "top2_6040":
                s = mom12.loc[t, [bond, self.tickers["tips"], bills]].dropna()
                if len(s) < 2:
                    continue
                ranked = s.sort_values(ascending=False)
                row[ranked.index[0]] = 0.6
                row[ranked.index[1]] = 0.4
            elif self.kind in ("best_of", "ballast_701515"):
                s = mom12.loc[t, [bond, bills]].dropna()
                need_extra = ["gold", "mf"] if self.kind == "ballast_701515" else []
                extra_ok = all(pd.notna(me.loc[t, self.tickers[r]]) for r in need_extra)
                if len(s) < 2 or not extra_ok:
                    continue
                winner = s.sort_values(ascending=False).index[0]
                if self.kind == "best_of":
                    row[winner] = 1.0
                else:
                    row[winner] = 0.70
                    row[self.tickers["gold"]] = 0.15
                    row[self.tickers["mf"]] = 0.15
            elif self.kind == "haa_riskoff":
                s = score.loc[t, [bond, bills]].dropna()
                if len(s) < 2:
                    continue
                row[s.sort_values(ascending=False).index[0]] = 1.0
            elif self.kind == "trend7":
                slots = [self.tickers[r] for r in ("bond_int", "bond_long", "tips", "gold", "mf", "commod", "dollar")]
                cash = self.tickers["cash"]
                if me.loc[t, slots + [cash]].isna().any() or sma.loc[t, slots].isna().any():
                    continue
                w = 1.0 / len(slots)
                for asset in slots:
                    dest = asset if me.loc[t, asset] > sma.loc[t, asset] else cash
                    row[dest] += w
            weights.loc[t] = row
        valid = weights.dropna(how="all")
        if not valid.empty:
            sums = valid.sum(axis=1)
            bad = ~np.isclose(sums.values, 1.0, atol=1e-10)
            if bad.any():
                raise RuntimeError(
                    f"Ballast sleeve monthly weights do not sum to 1.0. First bad date: {valid.index[bad][0]}"
                )
        return weights

    def _ballast_run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float) -> AlgoResult:
        monthly_weights = self._ballast_monthly_weights(prices_daily)
        start_date = self._ballast_valid_start(prices_daily)
        self._start_date = start_date
        px = self._with_mf_chain(prices_daily)[self.investable].loc[start_date:].sort_index()
        x_d = px.pct_change().add(1.0).fillna(1.0)
        combined_index = monthly_weights.index.union(px.index).sort_values()
        b_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)
        b_d = b_d.fillna(0.0).reindex(columns=self.investable)
        daily_sums = b_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily ballast sleeve weights do not sum to 1.0. First bad date: {bad_dates[0]}")
        res = AlgoResult(x_d, b_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def _ballast_run(self, prices):
        work = self._with_mf_chain(prices)
        chain_cols = [c for c in ("DBMF", "RYMFX") if c in work.columns and self.tickers and "mf" in self.tickers]
        clean, _ = self.strip_until_all_tickers_valid(work[self.investable])
        for col in chain_cols:
            clean[col] = work[col].reindex(clean.index)
        return self.run_daily_direct(clean)

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        if self.kind:
            return self._ballast_valid_start(prices_daily)
        missing = [a for a in self.funds if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)

        need = self.lookback_months + 1
        valid_dates = []
        for asset in self.funds:
            s = prices_m[asset].dropna()
            if len(s) < need:
                raise ValueError(f"{asset} has only {len(s)} monthly observations; at least {need} required.")
            valid_dates.append(s.index[need - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        if self.kind:
            return self._ballast_monthly_weights(prices_daily)
        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)

        # Trailing 12-month total return per fund (index-preserving)
        mom12 = prices_m.pct_change(self.lookback_months)

        B = pd.DataFrame(np.nan, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            srow = mom12.loc[date].dropna()
            row = pd.Series(0.0, index=self.investable)
            if srow.empty:
                # No valid momentum yet — park in the last fund (T-bills)
                # (pre-start only; run() strips leading history anyway)
                row[self.funds[-1]] = 1.0
            else:
                winner = srow.sort_values(ascending=False).index[0]
                row[winner] = 1.0

            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(
                f"Monthly Defensive Rotation weights do not sum to 1.0. First bad date: {B.index[bad][0]}"
            )

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        if self.kind:
            return self._ballast_run_daily_direct(prices_daily, initial_wealth)

        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        # Convention A: B_d[t] = weights decided at close t; the
        # runner's B.shift(1) applies the one-day execution lag. (The
        # pre-2026-10-13 inner .shift(1) double-lagged signals to t+2
        # in the runner.)
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(
                    f"Daily Defensive Rotation weights do not sum to 1.0. First bad date: {bad_dates[0]}"
                )

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        if self.kind:
            return self._ballast_run(S)
        # Strip on this mode's own funds only. The runner panel carries
        # the module's ten tickers; stripping on all of them would bind
        # defrot_default to KMLM's Dec 2020 inception (same defect as
        # the default prepare_panel trim — see prepare_panel above).
        missing = [a for a in self.investable if a not in S.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        S_clean, _ = self.strip_until_all_tickers_valid(S[self.investable])
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    for mode in ["defrot_default"]:
        cfg = DEFROT_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["funds"]))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2006-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = DefensiveRotation.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | MaxDD: {stats['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
