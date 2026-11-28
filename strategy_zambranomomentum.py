#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Oct  9 2026

@author: maulin

ZAMBRANO / VITRAL — LONG-ONLY MULTI-ASSET MOMENTUM
(Zambrano & Rizzolo, Vitral Advisors, Sept 2022)
-------------------------------------------------------------------
Paper idea in brief (summarized, not quoted): a long-only multi-asset
momentum strategy built to minimize "model specification risk" by
aggregating MANY momentum specifications instead of optimizing one.

Universe (15 ETFs):
  Risk-on (13): SPY QQQ IWM VGK EWJ EEM VNQ DBC DBA GLD LQD HYG TLT
  Risk-off (2): SHV (cash) IEF (medium-term Treasuries)

Nine momentum signals = 3 measures x 3 lookbacks, evaluated at each
month-end from daily total-return prices:
  1. Total-return momentum:        r = P_t / P_{t-n} - 1,  n = 3/6/12 months
  2. Price minus moving average:   r = P_t / SMA_n(t) - 1, n = 50/100/200 days
  3. Risk-adjusted momentum:       r = ln(P_t/P_{t-n}) / sum|daily log rets|,
                                   n = 3/6/12 months  (penalizes "inefficient"
                                   trends; = efficiency-ratio style score)

Correlation adjustment (paper's preferred "alternative #2", divisive):
  phi = r / (1 + rho),
  rho = correlation of the asset's daily returns with the equally-weighted
        13-asset risk-on portfolio over the signal's formation window.
  Positive rho penalizes the score, negative rho enhances it.

Aggregation — "scores approach" (paper's preferred aggregation):
  Per signal, rank the 13 risk-on assets by phi; assign 14-rank points
  (13 for #1 ... 1 for #13); sum points across the 9 signals; select the
  TOP 5 by total score, equal weight 1/5.

Absolute-momentum filter: an asset counts as "negative momentum" if more
than half (1/2-threshold) — or more than a third (1/3-threshold, the more
conservative variant) — of its 9 raw signals are negative. A top-5 pick
with negative momentum is substituted by the risk-off asset with the
highest aggregate score.

Protection layer (absolute-returns variant): risk-on exposure
  E = max(1 - n_neg / (N - q*N/4), 0),  N = 13 risk-on assets,
  n_neg = # of risk-on assets with negative momentum; q = 0 (low),
  q = 1 (medium). The top-5 sleeve (with substitutions) is scaled to E;
  the remainder (1 - E) goes to the best risk-off asset.

"Ensemble" aggregation (alternative): each of the 9 signals is its own
sub-strategy (top 5 by its phi, 1/5 each, negative picks -> that signal's
best risk-off asset); the 9 allocation vectors are averaged.

Signals at month-end M apply to month M+1 (no lookahead). No weights are
emitted before all 15 assets have a full 12-month history (warmup).

Modes:
  zambrano_scores_half   scores approach, 1/2 threshold, divisive adj.
  zambrano_scores_third  scores approach, 1/3 threshold (conservative)
  zambrano_ensemble      ensemble approach, divisive adj.
  zambrano_protect_low   scores 1/2 + low protection (q=0)
  zambrano_protect_mid   scores 1/2 + medium protection (q=1)

CITATIONS:
  - Enrique A. Zambrano & Carlos Rizzolo (Vitral Advisors),
    "Long-only multi-asset momentum: searching for absolute returns"
    (SSRN 4199648, Sept 2022). Paper backtest: daily observations
    12/31/2003 -> 05/31/2022, Bloomberg total-return indexes (pre-
    inception ETF history spliced with underlying index total returns),
    no transaction costs/fees. Key rows (divisive correlation
    adjustment, Table 4): scores 1/2 -> 11.08% CAGR / 11.60% vol /
    -22.30% MaxDD; scores 1/3 -> 12.01% / 11.22% / -14.47%; ensemble ->
    9.75% / 10.55% / -17.74%. With protection (Table 6): scores 1/2 low
    -> 9.51% / 8.81% / -11.66%; scores 1/2 mid -> 8.95% / 8.27% /
    -10.29%. Appendix: 2010-2019 regular ~8.2% CAGR, protective ~7.4%.
  - Local PDF: docs/literature/ssrn-4199648.pdf

NOTES:
  - Implements the paper's PREFERRED specification throughout: the
    "scores approach" aggregation with the DIVISIVE correlation
    adjustment (alternative #2). Pure-momentum (no adjustment) and the
    multiplicative adjustment (alternative #1) tables are not modeled.
  - Monthly month-end signals apply to the following month (no lookahead).
  - No weights are emitted before sufficient history exists (no
    zero-filling through the warmup).
  - Ensemble+protection combinations (Table 6 "Ensemble, low/mid
    protection") are not implemented as modes.

ASSUMPTIONS (flagged):
  - A1: score assignment: per signal, rank -> 14-rank points (13 for #1
    down to 1 for #13), summed equally across the 9 signals. The paper
    describes the scores approach but does not specify the point scheme.
  - A2: rho (correlation adjustment) is measured over the SAME formation
    window as each signal (daily returns), against the equally-weighted
    13-asset risk-on portfolio. The paper only shows 12-month average
    correlations descriptively (Table 1); the per-signal window is not
    stated.
  - A3: "risk-off asset with highest score" = SHV vs IEF ranked by summed
    correlation-adjusted signal scores across the 9 signals (3-rank
    points per signal); the same phi = r/(1+rho) formula is applied with
    rho vs the 13-asset portfolio. The paper does not define the
    risk-off ranking.
  - A4: protection layer interaction: final weights = E * w_base +
    (1-E) * best_risk_off, i.e. the top-5 sleeve (negative picks already
    substituted per the base rule) is scaled to exposure E and the
    remainder goes to the best risk-off asset.
  - A5: negative-momentum counting uses the 9 RAW (pre-adjustment)
    momentum signs; thresholds are strict: >1/2 -> >=5 of 9 signals,
    >1/3 -> >=4 of 9. (Sign is unchanged by the divisive adjustment
    since 1+rho > 0.)
  - A6: yfinance adjusted closes (total-return proxy) stand in for the
    paper's Bloomberg total-return indexes; NO pre-inception splicing
    with underlying indexes (clean real tickers only). SHV incepted
    Jan 2008, so the backtest starts Feb 2009 vs the paper's Dec 2003.
  - A7: month-end = last trading day of the calendar month; 3/6/12-month
    lookbacks measured in calendar months on month-end closes; 50/100/
    200-day SMAs and correlations in trading days.
SOURCE:
  - Paper/site: Zambrano & Rizzolo (Vitral Advisors), "Vitral"
      long-only multi-asset momentum, Sept 2022
    - Status: labeled reconstruction — one vol metric matches the paper
      (11.60% = 11.60%, per Oct 9 note), but full validation vs paper
      figures not done (see deviations: needs review)
    - What we implemented: 15-ETF universe (13 risk-on + SHV/IEF);
      9 momentum signals (3 measures x 3 lookbacks); correlation
      adjustment phi = r/(1+rho); scores approach (14-rank points summed
      across signals); top-5 equal-weight; absolute-momentum filter with
      risk-off substitution; protection-layer exposure scaling.
    - Our deviations: needs review (verify against paper).
    - Validation: see WHERE TO FIND RESULTS.

ALGORITHM INTUITION:
  Anti-specification-risk momentum: aggregate MANY momentum definitions instead of optimizing one, so no single lookback or measure drives the result. Bets the ensemble is more robust than any component.

WHEN IT WORKS:
  Persistent multi-asset trends where many momentum definitions agree — the ensemble picks the same winners regardless of specification (the paper's 2009-2019 sweet spot). The correlation adjustment favors winners that diversify the 13-asset risk-on basket; the protective layer scales down as negative-momentum breadth widens.

WHEN IT DOESN'T:
  Sharp V-reversals and momentum crashes where all nine definitions agree on the wrong assets at once — aggregation can't fix a shared blind spot. The protective variants lag V-recoveries because they de-risked into the rebound.

PAPER-UNIQUE ITEMS:
  - 3 measures x 3 lookbacks = 9 signals per asset per month.
    - Correlation adjustment (paper's "alternative #2", divisive):
      phi = r / (1 + rho) vs the 13-asset risk-on portfolio.
    - Scores approach: 14-rank points per signal, summed; top-5.
    - Absolute-momentum filter (1/2 and 1/3 thresholds) with risk-off
      substitution; protection-layer exposure E scaling.

DRAWDOWN ANATOMY:
  needs review — populate from a validation run.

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

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "DBA",
        "DBC",
        "EEM",
        "EWJ",
        "GLD",
        "HYG",
        "IEF",
        "IWM",
        "LQD",
        "QQQ",
        "SHV",
        "SPY",
        "TLT",
        "VGK",
        "VNQ",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# UNIVERSE
# ============================================================
RISK_ON = [
    "SPY",
    "QQQ",
    "IWM",
    "VGK",
    "EWJ",
    "EEM",
    "VNQ",
    "DBC",
    "DBA",
    "GLD",
    "LQD",
    "HYG",
    "TLT",
]
RISK_OFF = ["SHV", "IEF"]
INVESTABLE = sorted(set(RISK_ON + RISK_OFF))

# Nine signals: (measure, lookback) — lookback in calendar months for
# TR/RA, trading days for PMA.
SPECS = [
    ("TR", 3),
    ("TR", 6),
    ("TR", 12),
    ("PMA", 50),
    ("PMA", 100),
    ("PMA", 200),
    ("RA", 3),
    ("RA", 6),
    ("RA", 12),
]
N_RISKON = len(RISK_ON)
TOP_N = 5


# ============================================================
# ZAMBRANO MODE REGISTRY
# ============================================================
ZAMBRANO_MODE_REGISTRY = {
    "zambrano_scores_half": {
        "label": "Zambrano/Vitral scores approach, 1/2 neg-momentum threshold, divisive corr adj",
        "aggregation": "scores",
        "neg_threshold": 0.5,
        "protection_q": None,
        "citation": (
            "Zambrano & Rizzolo 2022 (SSRN 4199648), Table 4 divisive: scores 1/2 -> "
            "11.08% CAGR / 11.60% vol / -22.30% MaxDD, 12/31/2003->05/31/2022"
        ),
    },
    "zambrano_scores_third": {
        "label": "Zambrano/Vitral scores approach, 1/3 neg-momentum threshold (conservative)",
        "aggregation": "scores",
        "neg_threshold": 1.0 / 3.0,
        "protection_q": None,
        "citation": (
            "Zambrano & Rizzolo 2022 (SSRN 4199648), Table 4 divisive: scores 1/3 -> "
            "12.01% CAGR / 11.22% vol / -14.47% MaxDD, 12/31/2003->05/31/2022"
        ),
    },
    "zambrano_ensemble": {
        "label": "Zambrano/Vitral ensemble approach (9 sub-strategies averaged), divisive corr adj",
        "aggregation": "ensemble",
        "neg_threshold": 0.5,
        "protection_q": None,
        "citation": (
            "Zambrano & Rizzolo 2022 (SSRN 4199648), Table 4 divisive: ensemble -> "
            "9.75% CAGR / 10.55% vol / -17.74% MaxDD, 12/31/2003->05/31/2022"
        ),
    },
    "zambrano_protect_low": {
        "label": "Zambrano/Vitral scores 1/2 + low protection (q=0)",
        "aggregation": "scores",
        "neg_threshold": 0.5,
        "protection_q": 0,
        "citation": (
            "Zambrano & Rizzolo 2022 (SSRN 4199648), Table 6: scores 1/2 low -> "
            "9.51% CAGR / 8.81% vol / -11.66% MaxDD, 12/31/2003->05/31/2022"
        ),
    },
    "zambrano_protect_mid": {
        "label": "Zambrano/Vitral scores 1/2 + medium protection (q=1)",
        "aggregation": "scores",
        "neg_threshold": 0.5,
        "protection_q": 1,
        "citation": (
            "Zambrano & Rizzolo 2022 (SSRN 4199648), Table 6: scores 1/2 mid -> "
            "8.95% CAGR / 8.27% vol / -10.29% MaxDD, 12/31/2003->05/31/2022"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "ZambranoMomentum": [
        "zambrano_scores_half",
        "zambrano_scores_third",
        "zambrano_ensemble",
        "zambrano_protect_low",
        "zambrano_protect_mid",
    ],
}


# ============================================================
# ZAMBRANO / VITRAL MULTI-ASSET MOMENTUM
# ============================================================
class ZambranoMomentum(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "ZambranoMomentum":
        key = mode.lower()

        if key not in ZAMBRANO_MODE_REGISTRY:
            raise ValueError(f"Unknown ZambranoMomentum registry mode: {mode}")

        cfg = ZAMBRANO_MODE_REGISTRY[key].copy()

        return ZambranoMomentum(
            mode=key,
            aggregation=kwargs.pop("aggregation", cfg["aggregation"]),
            neg_threshold=kwargs.pop("neg_threshold", cfg["neg_threshold"]),
            protection_q=kwargs.pop("protection_q", cfg["protection_q"]),
            **kwargs,
        )

    def __init__(
        self,
        mode="zambrano_scores_half",
        aggregation="scores",
        neg_threshold=0.5,
        protection_q=None,
        top_n=TOP_N,
        **kwargs,
    ):
        super().__init__(min_history_months=13, **kwargs)

        self.mode = mode
        self.aggregation = aggregation
        self.neg_threshold = neg_threshold
        self.protection_q = protection_q
        self.top_n = top_n

        self.risk_on = list(RISK_ON)
        self.risk_off = list(RISK_OFF)
        self.investable = list(INVESTABLE)
        self._start_date = None

    # --------------------------------------------------------
    # NINE CORRELATION-ADJUSTED MOMENTUM SIGNALS
    # --------------------------------------------------------
    def _compute_signals(self, prices_daily: pd.DataFrame):
        """Evaluate the 9 momentum signals at every month-end.

        Returns dict with:
          month_ends : DatetimeIndex of month-end evaluation dates
          phi   : {(measure, n): DataFrame} correlation-adjusted scores,
                  month-end x 13 risk-on assets
          raw   : {(measure, n): DataFrame} raw momentum r (same shape)
          phi_o : {(measure, n): DataFrame} correlation-adjusted scores,
                  month-end x 2 risk-off assets
        NaN anywhere in a month-end row means warmup/insufficient data.
        """
        px = prices_daily[self.investable].sort_index()
        me = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        me = me.sort_values()
        mpx = px.loc[me]  # month-end closes; rows = consecutive calendar months

        logret = np.log(px / px.shift(1))  # daily log returns
        simpret = px.pct_change(fill_method=None)  # daily simple returns
        ew_rets = simpret[self.risk_on].mean(axis=1)  # 13-asset EW portfolio

        # trailing-n-day SMAs for the PMA measure (aligned to month-ends)
        sma = {n: px.rolling(n).mean() for n in (50, 100, 200)}

        phi, raw, phi_o = {}, {}, {}
        for measure, n in SPECS:
            phi[(measure, n)] = pd.DataFrame(np.nan, index=me, columns=self.risk_on)
            raw[(measure, n)] = pd.DataFrame(np.nan, index=me, columns=self.risk_on)
            phi_o[(measure, n)] = pd.DataFrame(np.nan, index=me, columns=self.risk_off)

        {d: k for k, d in enumerate(me)}
        for k, t in enumerate(me):
            for measure, n in SPECS:
                if measure in ("TR", "RA"):
                    if k < n:
                        continue
                    t0 = me[k - n]  # formation-window start (month-end, exclusive)
                    p_t = mpx.loc[t]
                    p_t0 = mpx.loc[t0]
                    if measure == "TR":
                        r = p_t / p_t0 - 1.0
                    else:  # RA
                        num = np.log(p_t / p_t0)
                        win = (logret.index > t0) & (logret.index <= t)
                        den = logret.loc[win].abs().sum()
                        den = den.where(den > 0, np.nan)
                        r = num / den
                    win = (simpret.index > t0) & (simpret.index <= t)
                    w = simpret.loc[win]
                    rho = w.corrwith(ew_rets.loc[win]).reindex(self.investable)
                else:  # PMA, n in trading days
                    s = sma[n].loc[t]
                    r = px.loc[t] / s - 1.0
                    w = simpret.loc[:t].tail(n)
                    rho = w.corrwith(ew_rets.loc[:t].tail(n)).reindex(self.investable)

                rho = rho.fillna(0.0)  # degenerate zero-variance window guard
                adj = r / (1.0 + rho)

                raw[(measure, n)].loc[t] = r[self.risk_on]
                phi[(measure, n)].loc[t] = adj[self.risk_on]
                phi_o[(measure, n)].loc[t] = adj[self.risk_off]

        return {
            "month_ends": me,
            "phi": phi,
            "raw": raw,
            "phi_o": phi_o,
        }

    # --------------------------------------------------------
    # HELPERS
    # --------------------------------------------------------
    def _neg_counts(self, sig):
        """# of negative raw signals per risk-on asset (month-end x 13)."""
        neg = pd.DataFrame(0, index=sig["month_ends"], columns=self.risk_on)
        for spec in SPECS:
            neg = neg.add((sig["raw"][spec] < 0).astype(int), fill_value=0)
        return neg

    def _best_risk_off(self, sig):
        """Risk-off asset with the highest aggregate score per month-end
        (assumption A3). Returns Series indexed by month-end."""
        score = pd.DataFrame(0.0, index=sig["month_ends"], columns=self.risk_off)
        for spec in SPECS:
            ranks = sig["phi_o"][spec].rank(axis=1, ascending=False)
            score = score.add(3.0 - ranks, fill_value=0)
        return score.idxmax(axis=1)

    def _valid_months(self, sig):
        """Month-ends where every signal is defined for all 15 assets."""
        ok = pd.Series(True, index=sig["month_ends"])
        for spec in SPECS:
            ok &= sig["phi"][spec].notna().all(axis=1)
            ok &= sig["raw"][spec].notna().all(axis=1)
            ok &= sig["phi_o"][spec].notna().all(axis=1)
        return ok

    # --------------------------------------------------------
    # SCORES-APPROACH WEIGHTS
    # --------------------------------------------------------
    def _scores_weights(self, sig):
        # aggregate scores: per signal rank -> 14-rank points, summed (A1)
        total = pd.DataFrame(0.0, index=sig["month_ends"], columns=self.risk_on)
        for spec in SPECS:
            ranks = sig["phi"][spec].rank(axis=1, ascending=False)
            total = total.add(14.0 - ranks, fill_value=0)

        neg = self._neg_counts(sig)
        # strict "more than" threshold: >1/2 -> >=5 of 9; >1/3 -> >=4 of 9 (A5)
        neg_limit = self.neg_threshold * len(SPECS)
        is_neg = neg > neg_limit

        best_off = self._best_risk_off(sig)
        valid = self._valid_months(sig)

        B = pd.DataFrame(0.0, index=sig["month_ends"], columns=self.investable)
        for t in sig["month_ends"]:
            if not valid.loc[t]:
                continue  # warmup: no position
            picks = list(total.loc[t].nlargest(self.top_n).index)
            row = pd.Series(0.0, index=self.investable)
            for a in picks:
                leg = best_off.loc[t] if is_neg.loc[t, a] else a
                row[leg] += 1.0 / self.top_n
            B.loc[t] = row

        if self.protection_q is not None:
            q = self.protection_q
            n_neg = is_neg.sum(axis=1)
            exposure = (1.0 - n_neg / (N_RISKON - q * N_RISKON / 4.0)).clip(lower=0.0)
            Bp = pd.DataFrame(0.0, index=B.index, columns=self.investable)
            for t in sig["month_ends"]:
                if not valid.loc[t]:
                    continue
                e = float(exposure.loc[t])
                row = B.loc[t] * e
                row[best_off.loc[t]] += 1.0 - e
                Bp.loc[t] = row
            B = Bp

        return B

    # --------------------------------------------------------
    # ENSEMBLE-APPROACH WEIGHTS
    # --------------------------------------------------------
    def _ensemble_weights(self, sig):
        self._best_risk_off(sig)
        valid = self._valid_months(sig)

        # per-signal best risk-off (for the sub-strategy substitution)
        spec_best_off = {}
        for spec in SPECS:
            # fillna(-inf): warmup rows are all-NaN; their picks are never
            # used (guarded by `valid`), this only silences the idxmax warning
            spec_best_off[spec] = sig["phi_o"][spec].fillna(-np.inf).idxmax(axis=1)

        B = pd.DataFrame(0.0, index=sig["month_ends"], columns=self.investable)
        for t in sig["month_ends"]:
            if not valid.loc[t]:
                continue  # warmup: no position
            row = pd.Series(0.0, index=self.investable)
            for spec in SPECS:
                picks = list(sig["phi"][spec].loc[t].nlargest(self.top_n).index)
                neg_s = sig["raw"][spec].loc[t] < 0
                for a in picks:
                    leg = spec_best_off[spec].loc[t] if neg_s.loc[a] else a
                    row[leg] += (1.0 / self.top_n) / len(SPECS)
            B.loc[t] = row
        return B

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        sig = self._compute_signals(prices_daily)

        if self.aggregation == "scores":
            B = self._scores_weights(sig)
        elif self.aggregation == "ensemble":
            B = self._ensemble_weights(sig)
        else:
            raise ValueError(f"Unknown aggregation: {self.aggregation}")

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly Zambrano weights do not sum to 1.0. First bad date: {B.index[bad][0]}")
        return B

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.investable if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        sig = self._compute_signals(prices_daily)
        valid = self._valid_months(sig)
        first = valid[valid].index
        if len(first) == 0:
            raise ValueError("No valid Zambrano momentum signal in sample.")
        return first[0]

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(
        self,
        prices_daily: pd.DataFrame,
        initial_wealth: float = 1.0,
    ) -> AlgoResult:

        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        # Signal at month-end M applies to month M+1 (no lookahead).
        # #204: B must be decision-date aligned per Convention A
        # (result.py #102: B[t] = weights decided at close t, held during
        # t+1). The runner applies its own unconditional B.shift(1), so the
        # inner .shift(1) that used to sit here double-lagged every monthly
        # rebalance by a trading day (#135 bug class). Dropped; the runner's
        # single shift already activates each month-end signal on the next
        # trading day.
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily Zambrano weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN
# ============================================================
def _roll_prob_pos(equity):
    """P(1Y rolling return > 0%) and P(1Y rolling > -5%), paper's metrics."""
    roll = equity / equity.shift(252) - 1.0
    roll = roll.dropna()
    if len(roll) == 0:
        return np.nan, np.nan
    return (roll > 0).mean(), (roll > -0.05).mean()


def main():
    from utils_plotting import compute_stats

    print("Downloading 15-ETF Zambrano universe (yfinance, from 2006)...")
    prices = yf.download(INVESTABLE, start="2006-01-01", auto_adjust=True)["Close"]
    if isinstance(prices.columns, pd.MultiIndex):
        prices.columns = prices.columns.get_level_values(-1)
    prices = prices.ffill()
    print(f"Data: {prices.index[0].date()} -> {prices.index[-1].date()}")

    paper_targets = {
        "zambrano_scores_half": ("11.08%", "11.60%", "-22.30%"),
        "zambrano_scores_third": ("12.01%", "11.22%", "-14.47%"),
        "zambrano_ensemble": ("9.75%", "10.55%", "-17.74%"),
        "zambrano_protect_low": ("9.51%", "8.81%", "-11.66%"),
        "zambrano_protect_mid": ("8.95%", "8.27%", "-10.29%"),
    }

    for mode in ZAMBRANO_MODE_REGISTRY:
        algo = ZambranoMomentum.from_registry(mode)
        res = algo.run(prices)

        # --- verification: weights sum to 1.0, first active weight = 1.0 ---
        monthly_w = algo._compute_monthly_weights(
            prices[algo.investable].loc[prices[algo.investable].notna().all(axis=1).idxmax() :]
        )
        sums = monthly_w.sum(axis=1)
        active_m = sums[sums > 1e-12]
        assert np.allclose(active_m.values, 1.0, atol=1e-10), mode
        assert abs(active_m.iloc[0] - 1.0) < 1e-10, mode

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        active = res.B.sum(axis=1).shift(1).fillna(0) > 1e-12
        rets = rets.loc[active]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        p_pos, p_5 = _roll_prob_pos(equity)

        # 2010-2019 sub-window (paper appendix: regular ~8.2%, protective ~7.4%)
        sub = equity.loc["2010-01-01":"2019-12-31"]
        sub_stats = compute_stats(sub / sub.iloc[0]) if len(sub) > 2 else None

        tgt = paper_targets[mode]
        print(f"\n===== {mode} =====")
        print(
            f"  ours : {stats['Start']} -> {stats['End']} | "
            f"CAGR {stats['CAGR']:.2%} | Vol {stats['Vol']:.2%} | "
            f"Ret/Vol {stats['Sharpe']:.2f} | MaxDD {stats['MaxDD']:.2%} | "
            f"P(1Y>0) {p_pos:.1%} | P(1Y>-5%) {p_5:.1%}"
        )
        print(
            f"  paper: 2003-12-31 -> 2022-05-31 | "
            f"CAGR {tgt[0]} | Vol {tgt[1]} | MaxDD {tgt[2]} "
            f"(divisive corr adj; Bloomberg TR; no costs)"
        )
        if sub_stats is not None:
            print(
                f"  2010-2019 sub-window CAGR: {sub_stats['CAGR']:.2%} "
                f"(paper appendix: ~8.2% regular / ~7.4% protective)"
            )

    # --- spot-check allocations at a few month-ends (base mode) ---
    algo = ZambranoMomentum.from_registry("zambrano_scores_half")
    algo._compute_signals(prices[algo.investable].loc[prices[algo.investable].notna().all(axis=1).idxmax() :])
    Bm = algo._compute_monthly_weights(
        prices[algo.investable].loc[prices[algo.investable].notna().all(axis=1).idxmax() :]
    )
    print("\nSpot allocations (scores_half month-end weights):")
    for probe in ["2009-01-31", "2009-02-28", "2020-02-29", "2020-03-31", "2022-01-31", "2022-06-30"]:
        probe = pd.Timestamp(probe)
        if probe in Bm.index:
            w = Bm.loc[probe]
            w = w[w > 1e-9].round(3)
            print(f"  {probe.date()}: {dict(w)}")


if __name__ == "__main__":
    main()
