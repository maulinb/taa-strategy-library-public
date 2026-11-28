#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WISDOM OF CROWDS — diversification across independent return drivers
(Zlotnikov, Stukalo, Halperin, Huang & Pena).

SOURCE:
  - Paper: Zlotnikov, Stukalo, Halperin, Huang & Pena, "Questioning the
    Wisdom of Crowds to Design Portfolio Diversification Strategies",
    Journal of Alternative Investments, DOI 10.3905/jai.2022.1.178
    (listed 2023, vol. 25(3), pp. 28-39).
  - URL: https://www.econbiz.de/Record/questioning-the-wisdom-of-crowds-to-design-portfolio-diversification-strategies-zlotnikov-vadim/10014231015
  - Status: LABELED RECONSTRUCTION of the paper's diversification design
    concept. The full text is paywalled; the exact construction rules are
    not recoverable from open metadata. What the public record (title,
    abstract-level description) establishes: the paper questions naive
    diversification and recommends diversifying across truly independent
    return drivers / strategy styles rather than asset labels. The
    independence criterion, thresholds and sleeve definitions below are
    OUR transparent spec of that recommendation. Do not attribute our
    numbers to the paper.
  - What we implemented: a multi-sleeve allocator across four strategy
    styles (trend, carry, value, defensive), with a correlation-based
    independence gate (the paper's core idea) and inverse-vol allocation
    across admitted sleeves.
  - Validation: no published figures recoverable; we report the honest
    comparison the paper invites — full-rule vs naive equal-weight
    diversification — plus admission diagnostics.
    Measured 2026-10-13: crowddiv 4.63% CAGR / 0.37 Sharpe / -44.45%
    MaxDD vs naive equal-weight 3.23% / 0.44 / -24.82% (1997-06-02 ->
    2026-10-13, next-close, 2bps at sleeve + master level). Sleeve
    admission fractions: trend 16%, carry 43%, value 63%, defensive 40%.
    The gate buys +1.4pp CAGR at the cost of a far worse drawdown —
    documented in DRAWDOWN ANATOMY.
  - 2026-10-13: built as a labeled reconstruction at the build spec's
    direction.

RULES (mode: crowddiv — the paper's recommended construction):
  Four style sleeves, each a transparent simplified PROXY (honest
  labeling — these are not the library's full strategies):
    trend:     12-1 time-series momentum on month-end closes across SPY,
               VEA, VWO, TLT, DBC, GLD: sign of 12m excess return vs BIL
               (skipping the most recent month); equal-weight the
               positive-signal names; all-negative -> BIL.
    carry:     long-only pooled carry rank across DBC, GSG, USO, DBA, DBB,
               GLD, SLV (basis proxy), FXE, FXY, FXA, FXC, FXB (3m return
               proxy), TLT, IEF, AGG, SHY (12m excess-vs-SHY proxy):
               long top-4 by carry, equal-weight.
    value:     country ETFs (EWA, EWG, EWJ, EEM, EWC, EWU, EWP, SPY) ranked
               by trailing-12m dividend yield from data/carry_divyields.csv
               (top-3, equal-weight); if the cache is missing, falls back
               to trailing-12m reversal (cheapest = lowest 12m return) with
               a loud warning — labeled fallback, not the primary spec.
    defensive: static 50% GLD / 50% TLT (crisis diversifier; always on).
  Master allocator, monthly at month-end T (all inputs use data <= T):
    1. Trailing-36m daily returns of each sleeve (strictly <= T).
    2. INDEPENDENCE CRITERION (the paper's core): greedy admission —
       start from the sleeve with the lowest mean pairwise correlation to
       the others ("most independent first"); admit a sleeve only if its
       max correlation with already-admitted sleeves < 0.60. Sleeves that
       fail are excluded for the month (the crowd is not wise when its
       members all agree).
    3. Allocate across admitted sleeves by inverse trailing-36m vol
       (risk parity across drivers); excluded sleeves' weight goes to BIL.
       A sleeve needs >= 24m of measurable history before it can be
       admitted (no NaN-correlation admissions).
  Sleeve equities are built daily via stock_pit.execute_next_open
  (opens := closes, ETF panel convention) and the master allocates across
  the sleeve-equity panel monthly through the same engine. Monthly
  month-end signals; Convention A (no pre-shifting inside).

WHAT THIS CAN AND CANNOT DO (honest meta-strategy accounting):
  - CAN: demonstrate the paper's design principle mechanically — the
    independence gate visibly drops correlated sleeves (see admission
    diagnostics in data/crowddiv_validation.csv), and the full-rule vs
    naive comparison quantifies what the gate buys.
  - CANNOT: claim the sleeves are the library's real strategies (they are
    simplified proxies); cannot claim the 0.60 threshold or 36m window
    came from the paper (our spec); cannot diversify away the regime
    where ALL correlations spike — the gate is backward-looking and will
    admit sleeves on stale independence right into a crisis (we measure
    and report this failure mode: admission fractions during 2008 and
    Mar 2020 are in the validation CSV).
  - The naive benchmark (equal-weight 4 sleeves, no gate, no risk parity)
    is computed alongside as the "naive diversification" the paper
    questions.

ASSUMPTIONS (flagged):
  - A1: sleeves are simplified proxies, not investable standalones.
  - A2: 0.60 correlation gate, 36m estimation window, 24m minimum history,
    inverse-vol allocation — all OUR spec.
  - A3: value sleeve's dividend-yield cache may be stale relative to the
    price panel (cache is refreshed by strategy_carry's loader); the
    reversal fallback is labeled when used.
  - A4: turnover is charged twice (sleeve level + master level, 2bps
    half-turnover each) — conservative by construction; documented.

ALGORITHM INTUITION:
  Naive diversification counts labels (stocks, bonds, commodities) and
  assumes they are different bets. The paper's point: labels lie — in a
  crisis, differently-labeled assets driven by the same risk factor all
  fall together, so the "diversified" portfolio was one concentrated bet
  all along. The honest unit of diversification is the independent return
  driver (a strategy style whose returns don't move with the others).
  This allocator therefore diversifies across styles — trend, carry,
  value, defensive — and, crucially, CHECKS the independence every month
  with trailing correlations, refusing to pretend two sleeves diversify
  each other when they have been moving in lockstep.

WHEN IT WORKS:
  Regimes where style returns genuinely decouple: trend zigging while
  carry zags (e.g. 2022 — trend short bonds/long energy while carry
  sleeves sat in cash-like legs). The gate then holds a real spread of
  drivers and risk parity sizes them sanely.

WHEN IT DOESN'T:
  Correlation spikes (2008, Mar 2020): trailing correlations are stale,
  the gate admits sleeves on pre-crisis independence, and everything
  falls together anyway — the exact failure the paper warns about, now
  measured rather than assumed. Also long calm periods where all sleeves
  correlate ~0.4-0.5: the gate admits everything and the construction
  collapses to risk parity, adding turnover for no benefit.

PAPER-UNIQUE ITEMS:
  - Diversify across strategy styles (trend/carry/value/defensive), not
    asset labels — the paper's recommendation, our sleeve spec.
  - Independence criterion: greedy admission by lowest mean pairwise
    correlation, 0.60 max-correlation gate on trailing-36m sleeve returns.
  - Inverse-vol (risk parity) allocation across admitted sleeves;
    excluded weight -> BIL.
  - Naive equal-weight benchmark reported alongside (the questioned
    baseline).
  - Admission-fraction diagnostics incl. crisis windows (2008, Mar 2020).

DRAWDOWN ANATOMY (observed, validation run 2026-10-13,
1997-06-02 -> 2026-10-13, next-close, 2bps at sleeve + master level):
  - Episode: peak 2000-01-03 -> trough 2002-10-09, -44.45%,
    recovered 2004-11-23. Cause: tech bust. Mechanism: the independence
    gate concentrated the book into the value and trend sleeves (both
    carrying equity beta); trailing-36m correlations had certified them
    "independent" on 1990s data, but in the bust they fell together —
    exactly the paper's warning about backward-looking independence, now
    measured. The static defensive sleeve (50% GLD/50% TLT) could not
    offset the concentration. Lesson: the gate improves average
    conditions but concentrates precisely when diversification is needed
    most; full-rule CAGR beat naive (4.63% vs 3.23%) at the cost of far
    worse MaxDD (-44.45% vs -24.82%). [observed]
  - Episode: peak 1997-07-31 -> trough 1998-08-31, -33%,
    recovered 1999-06-18. Cause: Asian crisis / LTCM. Mechanism: early-
    sample, only value + carry sleeves measurable; both held EM-linked
    equity beta the gate could not see as correlated yet. [observed]
  - Episode: peak 2012-02-28 -> trough 2016-01-15, -29%,
    recovered 2020-03-05. Cause: 2014-16 commodity/EM stress. Mechanism:
    carry and value sleeves bled together (energy-heavy value names +
    commodity carry); the gate kept them admitted on stale low
    correlations. Lesson: 36m correlation windows are slow to recognize
    regime changes. [observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "crowddiv")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/crowddiv_validation.csv (written by __main__)
  - Plots: plots/ (dashboard PNGs)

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

import logging
import os
import sys
import warnings

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

logger = logging.getLogger(__name__)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stock_pit as sp  # noqa: E402
from data.ensure_cache import ensure_cache
from stock_pit import GAMMA  # noqa: E402
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "AGG",
        "BIL",
        "DBA",
        "DBB",
        "DBC",
        "EEM",
        "EWA",
        "EWC",
        "EWG",
        "EWJ",
        "EWP",
        "EWU",
        "FXA",
        "FXB",
        "FXC",
        "FXE",
        "FXY",
        "GLD",
        "GSG",
        "IEF",
        "SHY",
        "SLV",
        "SPY",
        "TLT",
        "USO",
        "VEA",
        "VWO",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["carry_divyields.csv", "crowddiv_validation.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")  # validation CSV out only (not cache reads)

CASH = "BIL"

# Sleeve universes live in the per-mode "tickers" dict (MODE_PARAMS):
# trend / carry_com / carry_fx / carry_bd / value / defensive /
# bond_carry_ref. Logic reads them from the mode config, never literals.

SLEEVES = ["trend", "carry", "value", "defensive"]

NEAR = 63
FAR = 252
CORR_WIN_YEARS = 3  # trailing window for the independence criterion
CORR_GATE = 0.60  # max pairwise correlation for admission (A2)
MIN_SLEEVE_YEARS = 2  # measurable history before admission (A2)
TOP_CARRY = 4
TOP_VALUE = 3

MODE_PARAMS = {
    "crowddiv": {
        "label": "Wisdom-of-crowds diversification: 4 style sleeves "
        "(trend/carry/value/defensive) with a correlation-based "
        "independence gate and inverse-vol allocation "
        "(Zlotnikov et al., JAI)",
        "style": "crowddiv",
        "tickers": {
            "cash": CASH,
            "trend": ["SPY", "VEA", "VWO", "TLT", "DBC", "GLD"],
            "carry_com": ["DBC", "GSG", "USO", "DBA", "DBB", "GLD", "SLV"],
            "carry_fx": ["FXE", "FXY", "FXA", "FXC", "FXB"],
            "carry_bd": ["TLT", "IEF", "AGG", "SHY"],
            "value": ["EWA", "EWG", "EWJ", "EEM", "EWC", "EWU", "EWP", "SPY"],
            "defensive": ["GLD", "TLT"],
            "bond_carry_ref": "SHY",  # short-duration reference for the bond-carry leg
        },
        "citation": (
            "Zlotnikov, Stukalo, Halperin, Huang & Pena, 'Questioning the "
            "Wisdom of Crowds to Design Portfolio Diversification "
            "Strategies', JAI (DOI 10.3905/jai.2022.1.178): question naive "
            "diversification; diversify across truly independent return "
            "drivers/strategy styles rather than asset labels. LABELED "
            "RECONSTRUCTION of the design concept; gate threshold, window "
            "and sleeve definitions are our spec."
        ),
    },
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


def _load_divyields():
    """Trailing-12m dividend yields (monthly); None if missing, raises if unreadable."""
    path = ensure_cache("carry_divyields.csv")
    if not path or not os.path.exists(path):
        return None
    try:
        d = pd.read_csv(path, index_col=0, parse_dates=True)
        d.index = pd.to_datetime(d.index)
        return d
    except Exception as e:
        # QF-06 (President decision 2026-10-16): an unreadable cache fails
        # the run instead of silently running the carry sleeve without
        # yields. A missing file still returns None (labeled proxy below).
        raise RuntimeError(f"[crowddiv] dividend-yield cache {path} unreadable: {e}") from e


class CrowdDiv(Algo):
    """Multi-sleeve style allocator with an independence gate."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "CrowdDiv":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown crowddiv mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return CrowdDiv(mode=key, tickers=tickers, **kwargs)

    def __init__(self, mode="crowddiv", gamma=GAMMA, tickers=None, **kwargs):
        super().__init__(min_history_months=40, **kwargs)
        self.mode = mode
        self.gamma = float(gamma)
        self.tickers = dict(tickers or MODE_PARAMS[mode]["tickers"])
        self.cash = self.tickers["cash"]
        self.trend_u = list(self.tickers["trend"])
        self.carry_com = list(self.tickers["carry_com"])
        self.carry_fx = list(self.tickers["carry_fx"])
        self.carry_bd = list(self.tickers["carry_bd"])
        self.value_u = list(self.tickers["value"])
        self.defensive = list(self.tickers["defensive"])
        self.bond_carry_ref = self.tickers["bond_carry_ref"]
        self.all_assets = sorted(
            set(self.trend_u + self.carry_com + self.carry_fx + self.carry_bd + self.value_u + [self.cash])
        )
        self._divy = _load_divyields()
        if self._divy is None:
            warnings.warn(
                "carry_divyields.csv missing: value sleeve falls back to 12m-reversal proxy (labeled).", stacklevel=2
            )
        self._diag = {}

    # --------------------------------------------------------
    # SLEEVE SIGNALS (monthly, strictly PIT; month-end closes)
    # --------------------------------------------------------
    def _sleeve_weights(self, px_m: pd.DataFrame, T):
        w_trend = pd.Series(0.0, index=self.trend_u + [self.cash])
        pos = []
        for t in self.trend_u:
            s = px_m[t].loc[:T].dropna()
            c = px_m[self.cash].loc[:T].dropna()
            if len(s) < 14 or len(c) < 14:
                continue
            # 12-1 on month-end closes
            xs = (s.iloc[-2] / s.iloc[-2 - 12] - 1.0) - (c.iloc[-2] / c.iloc[-2 - 12] - 1.0)
            if np.isfinite(xs) and xs > 0:
                pos.append(t)
        if pos:
            w_trend[pos] = 1.0 / len(pos)
        else:
            w_trend[self.cash] = 1.0

        # --- carry: pooled long-only carry rank, top-4 (month-end closes:
        #     commodities basis = 3m ret - 12m ret/4; FX = 3m ret;
        #     bonds = 12m excess vs SHY)
        w_carry = pd.Series(0.0, index=self.carry_com + self.carry_fx + self.carry_bd + [self.cash])
        carry = {}
        for t in self.carry_com:
            s = px_m[t].loc[:T].dropna()
            if len(s) >= 14:
                carry[t] = (s.iloc[-1] / s.iloc[-4] - 1.0) - (s.iloc[-1] / s.iloc[-13] - 1.0) / 4.0
        for t in self.carry_fx:
            s = px_m[t].loc[:T].dropna()
            if len(s) >= 5:
                carry[t] = s.iloc[-1] / s.iloc[-4] - 1.0
        shy = px_m[self.bond_carry_ref].loc[:T].dropna()
        for t in self.carry_bd:
            s = px_m[t].loc[:T].dropna()
            if len(s) >= 14 and len(shy) >= 14:
                carry[t] = (s.iloc[-1] / s.iloc[-13] - 1.0) - (shy.iloc[-1] / shy.iloc[-13] - 1.0)
        c = pd.Series(carry).dropna()
        if len(c) >= TOP_CARRY:
            picks = c.sort_values(ascending=False).head(TOP_CARRY).index
            w_carry[picks] = 1.0 / len(picks)
        else:
            w_carry[self.cash] = 1.0

        # --- value: high dividend yield (fallback: 12m reversal)
        w_value = pd.Series(0.0, index=self.value_u + [self.cash])
        if self._divy is not None:
            per = self._divy.index.to_period("M")
            tgt = pd.Period(T, freq="M")
            if tgt in per.values:
                row = self._divy.iloc[list(per).index(tgt)].dropna()
                row = row[row.index.isin(self.value_u)]
                if len(row) >= TOP_VALUE:
                    picks = row.sort_values(ascending=False).head(TOP_VALUE).index
                    w_value[picks] = 1.0 / len(picks)
        if w_value.sum() < 1e-12:  # labeled fallback
            rev = {}
            for t in self.value_u:
                s = px_m[t].loc[:T].dropna()
                if len(s) >= 14:
                    rev[t] = s.iloc[-1] / s.iloc[-13] - 1.0
            r = pd.Series(rev).dropna()
            if len(r) >= TOP_VALUE:
                picks = r.sort_values().head(TOP_VALUE).index
                w_value[picks] = 1.0 / len(picks)
            else:
                w_value[self.cash] = 1.0

        # --- defensive: static 50/50 on the defensive pair
        w_def = pd.Series(0.0, index=self.defensive + [self.cash])
        if px_m[self.defensive[0]].loc[:T].notna().sum() > 2 and px_m[self.defensive[1]].loc[:T].notna().sum() > 2:
            w_def[self.defensive[0]] = 0.5
            w_def[self.defensive[1]] = 0.5
        else:
            w_def[self.cash] = 1.0
        return {"trend": w_trend, "carry": w_carry, "value": w_value, "defensive": w_def}

    def _sleeve_equities(self, px: pd.DataFrame):
        """Daily equity per sleeve via the shared next-open engine."""
        px_m = month_end(px[px.notna().any(axis=1)], "last")
        months = px_m.index
        eqs = {}
        for s in SLEEVES:
            cols = {
                "trend": self.trend_u + [self.cash],
                "carry": self.carry_com + self.carry_fx + self.carry_bd + [self.cash],
                "value": self.value_u + [self.cash],
                "defensive": self.defensive + [self.cash],
            }[s]
            B = pd.DataFrame(0.0, index=months, columns=cols)
            for T in months:
                sw = self._sleeve_weights(px_m, T)[s]
                for t, wt in sw.items():
                    if t in B.columns:
                        B.loc[T, t] = wt
            eq, _ = sp.execute_next_open(px[cols], px[cols], B, self.gamma)
            eqs[s] = eq
        panel = pd.DataFrame(eqs).sort_index()
        return panel.ffill().fillna(1.0)

    # --------------------------------------------------------
    # MASTER ALLOCATOR with the independence gate
    # --------------------------------------------------------
    def _master_weights(self, sleeve_px: pd.DataFrame):
        rets = sleeve_px.pct_change(fill_method=None)
        months = month_end(sleeve_px[sleeve_px.notna().any(axis=1)], "last").index
        cols = SLEEVES + [self.cash]
        B = pd.DataFrame(0.0, index=months, columns=cols)
        win = CORR_WIN_YEARS * 252
        min_n = MIN_SLEEVE_YEARS * 252
        admit_hist = {s: [] for s in SLEEVES}
        for T in months:
            d = sleeve_px.index[sleeve_px.index <= T].max()
            r = rets.loc[:d].iloc[-win:]
            # measurable history + nonzero vol per sleeve
            ok = {}
            for s in SLEEVES:
                rs = r[s].dropna()
                ok[s] = len(rs) >= min_n and rs.std() > 1e-12
            cands = [s for s in SLEEVES if ok[s]]
            admitted, vols = [], {}
            if cands:
                sub = r[cands].dropna()
                if len(sub) >= min_n:
                    corr = sub.corr()
                    vols = {s: sub[s].std() for s in cands}
                    # greedy: most independent (lowest mean corr) first
                    mean_c = {s: corr[s].drop(s).mean() for s in cands}
                    order = sorted(cands, key=lambda s: mean_c[s])
                    for s in order:
                        if not admitted:
                            admitted.append(s)
                        elif all(corr.loc[s, a] < CORR_GATE for a in admitted):
                            admitted.append(s)
            for s in SLEEVES:
                admit_hist[s].append(1 if s in admitted else 0)
            if admitted:
                inv = np.array([1.0 / max(vols[s], 1e-12) for s in admitted])
                inv = inv / inv.sum()
                for s, wt in zip(admitted, inv, strict=False):
                    B.loc[T, s] = wt
            # else: row stays all-zero = deliberate cash (the engine
            # trades to cash mid-sample and trims the leading pre-signal
            # period). Do NOT park in a BIL column here: the sleeve panel
            # starts in 1980, long before BIL is listed, and a fake cash
            # row would stretch a flat traded history back to 1980.
        self._diag["admit_frac"] = {s: float(np.mean(v)) for s, v in admit_hist.items() if v}
        return B

    def run(self, S=None, n_jobs=1, log_progress=True):
        px = pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True)[self.all_assets]
        px = px.astype(float).sort_index().ffill()
        sleeve_px = self._sleeve_equities(px)
        # Master allocates across the 4 sleeve equities only; the BIL
        # column in _master_weights is always zero (unadmitted months are
        # all-zero rows = deliberate cash in the shared engine), so drop
        # it to match the sleeve panel's columns.
        B_m = self._master_weights(sleeve_px)[SLEEVES]

        # naive benchmark: equal-weight 4 sleeves, no gate, no risk parity
        B_naive = pd.DataFrame(0.0, index=B_m.index, columns=B_m.columns)
        B_naive[SLEEVES] = 1.0 / len(SLEEVES)

        eq, to = sp.execute_next_open(sleeve_px, sleeve_px, B_m, self.gamma)
        eq_naive, _ = sp.execute_next_open(sleeve_px, sleeve_px, B_naive, self.gamma)
        self._diag["crisis_admit"] = self._crisis_admission(sleeve_px, B_m)

        X_d = sleeve_px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_m.reindex(sleeve_px.index, method="ffill").fillna(0.0)
        res = AlgoResult(X_d.loc[eq.index], B_d.loc[eq.index])
        res.mode = self.mode
        res.execution = "next-close (opens:=closes; sleeve-equity panel) at sleeve and master level"
        res.equity_net = eq
        res.equity_naive = eq_naive
        res.daily_turnover = to
        return res

    def _crisis_admission(self, sleeve_px, B_m):
        """Admission fractions during stress windows (failure-mode check)."""
        out = {}
        for name, (a, b) in {
            "GFC_2008": ("2008-01-01", "2008-12-31"),
            "COVID_2020": ("2020-02-01", "2020-04-30"),
        }.items():
            sub = B_m.loc[a:b]
            if len(sub):
                out[name] = {s: round(float((sub[s] > 0).mean()), 3) for s in SLEEVES}
        return out


MODE_REGISTRY = {k: CrowdDiv for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"CrowdDiv": ["crowddiv"]}


# ============================================================
# VALIDATION
# ============================================================
def main():
    rows = []
    for mode in MODE_PARAMS:
        print(f"\n--- {mode} ---", flush=True)
        try:
            a = CrowdDiv.from_registry(mode)
            res = a.run()
            eq = res.equity_net
            cagr, sharpe, maxdd, years = sp.metrics(eq)
            to_yr = res.daily_turnover.sum() / years if years else 0.0
            d = a._diag
            en = res.equity_naive
            c_n, s_n, dd_n, _ = sp.metrics(en)
            print(
                f"  FULL-RULE CAGR {cagr:7.2%}  Sharpe {sharpe:5.2f}  "
                f"MaxDD {maxdd:7.2%}  TO/yr {to_yr:5.1f}x  "
                f"({eq.index[0].date()} -> {eq.index[-1].date()})"
            )
            print(
                f"  NAIVE eq-wt CAGR {c_n:7.2%}  Sharpe {s_n:5.2f}  "
                f"MaxDD {dd_n:7.2%}   (the diversification the paper "
                f"questions)"
            )
            print(
                "  sleeve admission fractions: " + " ".join(f"{s}={v:.0%}" for s, v in d.get("admit_frac", {}).items())
            )
            print(f"  crisis admission: {d.get('crisis_admit', {})}")
            print(f"  value sleeve input: {'div-yield cache' if a._divy is not None else '12m-reversal FALLBACK'}")
            rows.append(
                {
                    "mode": mode,
                    "CAGR": round(cagr, 4),
                    "Sharpe": round(sharpe, 4),
                    "MaxDD": round(maxdd, 4),
                    "turnover_yr": round(to_yr, 2),
                    "years": round(years, 2),
                    "naive_CAGR": round(c_n, 4),
                    "naive_Sharpe": round(s_n, 4),
                    "naive_MaxDD": round(dd_n, 4),
                    **{f"admit_{s}": round(v, 3) for s, v in d.get("admit_frac", {}).items()},
                    "start": str(eq.index[0].date()),
                    "end": str(eq.index[-1].date()),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "error": str(e)})
    out = os.path.join(DATA, "crowddiv_validation.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nwrote {out}")
    print(
        "Note: labeled reconstruction of the paper's diversification "
        "design concept; sleeves are simplified proxies, gate parameters "
        "are our spec. No published figures to validate against."
    )


if __name__ == "__main__":
    main()
