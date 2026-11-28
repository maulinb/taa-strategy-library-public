#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BREADTH MOMENTUM + HIDDEN MARKOV REGIME DETECTION (Chua 2026)
=============================================================

1. SOURCE
   Paper: Vivien Pei Wen Chua (Meadowfield Capital),
   "Breadth Momentum and Hidden Markov Regime Detection: A Composite
   Signal for Tactical Equity Allocation", SSRN abstract=6965179
   (25 March 2026). URL: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6965179
   Replication status: faithful re-implementation of the paper's composite
   strategy and its two single-signal decompositions.
   What was implemented: 19-country-ETF universe (SPY, EWC, EWU, EWG, EWQ,
   EWI, EWP, EWN, EWD, EWL, EWJ, EWA, EWH, EWS, EWZ, EWW, EWY, EWT, EZA);
   breadth gate = fraction of the 19 with positive trailing 6-month total
   return, bear when < 0.5; 3-state Gaussian HMM on 6 daily features of the
   equal-weighted 19-ETF basket (1-day return, 21-day realized vol, 63-day
   return, 126-day drawdown, 21-day change in 10Y yield, 10Y-3M slope),
   walk-forward 5-year rolling window refit every 12 months via Baum-Welch,
   risk-off state = highest mean vol + lowest mean return, bear when
   filtered posterior >= 0.5 at month-end; composite AND rule (defensive
   only when both gates bear); bullish -> equal-weight top 3 by 6-month
   momentum; defensive -> TLT if its trailing 3-month return > 0 else cash
   (BIL; pre-BIL synthetic from FRED DTB3); month-end signals, next-open
   execution; zero costs baseline.
   Deviations (all labeled):
     [D1] Pre-2007 cash: paper uses FRED 3-month T-bill before BIL's May
          2007 inception; we synthesize daily cash from monthly DTB3
          (ffill) instead of the paper's exact series. Post-2007 uses BIL.
     [D2] HMM warmup: the paper's 5-year training window is infeasible
          before 2008 (EZA inception Feb 2003) and the paper never explains
          the pre-2008 warmup. We use an EXPANDING window (min 1 year)
          until 5 years of data are available, then rolling 5-year.
          Documented choice; the paper is silent.
     [D3] Feature standardization: z-scores using training-window mean/std
          (causal, fixed at each refit). The paper does not mention scaling;
          without it EM's k-means++ init is dominated by the yield features'
          scale. Labeled judgment call.
     [D4] Risk-off identification: paper says "highest mean realized
          volatility and lowest mean return". We pick argmax(vol); tie-break
          by argmin(return), evaluated on unstandardized training means.
     [D5] Zero transaction costs (paper's baseline; robustness at 3/5/10bps
          not replicated).
     [D6] 6-month momentum = 126 trading days; 3-month = 63 trading days.
   Validation: paper Table 2 (2004-2025, monthly): composite 12.15% CAGR /
     0.72 Sharpe / -23.14% MaxDD / 12.88% defensive; breadth-only 11.40% /
     0.72 / -22.03% / 31.44% defensive; HMM-only 11.22% / 0.70 / -23.14% /
     20.08% defensive. Benchmarks: EW basket 0.53 / -58.0%; EFA 6.42% /
     0.46 / -57.4%; SPY ~10.65% / 0.77 / -50.8%.
   Measured (this file's main(), 2003-02->2026-10, daily): composite 12.16%
     CAGR (matches paper's 12.15%); breadth_only 10.33%; hmm_only 7.57%
     (GAP vs paper 11.22% — see DRAWDOWN ANATOMY). Monthly-methodology
     recompute: MaxDD still ~-40% (not paper's -23%), so the MaxDD gap is
     NOT a daily-vs-monthly artifact; likely sample start (2003 vs 2004),
     data vintage, or defensive-leg timing. AND diagnostic holds: composite
     defensive 14.4% << breadth_only 31.2% / hmm_only 28.4% (paper's core
     claim).
   Measured (this file's main()): see WHERE TO FIND RESULTS.

2. ALGORITHM INTUITION
   Two regime detectors look at the market through different lenses. Breadth
   momentum is cross-sectional: it counts how many of the 19 country markets
   are in a positive 6-month trend — a health check on participation. When
   fewer than half are positive, leadership is narrow and the rally is
   fragile. The HMM is time-series: it infers the latent statistical regime
   of the basket from returns, volatility, drawdown, and rate dynamics —
   what "kind" of market we're in, regardless of how many countries agree.
   Each alone fires many false bear flags (breadth at narrow-leadership tops
   that don't break; the HMM on transient vol spikes). The AND rule demands
   both agree: narrow participation AND turbulent statistical regime. That
   combination only fired at the genuine crises (2008, 2020, 2022), so the
   strategy spends ~13% of time defensive instead of ~20-31%, keeping more
   upside while still dodging the big drawdowns. When bullish, it holds the
   3 strongest-trend countries; when both gates agree it's a bear market,
   it hides in long Treasuries (or cash if bonds are falling too).

3. WHEN IT WORKS / WHEN IT DOESN'T
   Works when bear markets arrive as broad, persistent regime shifts that
   both detectors confirm: 2008 (breadth collapsed as all countries fell;
   HMM caught the vol regime), 2020 COVID crash, 2022 rate-driven bear.
   The AND rule's value is specifically in NOT defending during
   single-signal false alarms — narrow-leadership bull tops (breadth-only
   would hide; composite stays in) and vol spikes without breadth damage
   (HMM-only would hide; composite stays in).
   Doesn't work when (a) the crisis is too fast for monthly gates — a
   flash crash inside a month is fully suffered before the next signal;
   (b) both signals agree wrongly — a synchronized global selloff that
   quickly reverses (whipsaw: defensive through the rebound); (c) the
   defensive leg itself fails — 2022-style stock-bond correlation where
   TLT falls alongside equities (the TLT-3m filter mitigates by switching
   to cash, but cash still lags the equity rebound); (d) Baum-Welch finds a
   poor local optimum at a refit, mislabeling the risk-off state for up to
   12 months (paper acknowledges EM sensitivity; we observed it too — see
   DRAWDOWN ANATOMY).

4. PAPER-UNIQUE ITEMS
   19-country-ETF universe (excludes regional aggregates EFA/EEM/VGK and
   US sectors); breadth = fraction with positive 6m return, 0.5 threshold
   ("median state of the universe"); HMM features are BASKET-level (not
   per-ETF): 1d return, 21d realized vol, 63d return, 126d drawdown of the
   equal-weighted basket + 21d change in ^TNX + (^TNX - ^IRX) slope; 3-state
   Gaussian, 5-year rolling window, 12-month refit cadence, 0.5 posterior
   threshold ("natural decision boundary"); AND combination (not OR — the
   paper shows OR over-defends); top-3 equal-weight equity sleeve by 6m
   momentum; defensive TLT-vs-cash on TLT's own 3m return; month-end
   signals, next-open execution; zero-cost baseline with 3/5/10bps
   robustness (not replicated here).

5. DRAWDOWN ANATOMY
   Paper (2004-2025): composite MaxDD -23.14% vs EW basket -58.0%, EFA
   -57.4%, SPY -50.8% — the AND gate more than halves the passive
   drawdown while beating SPY's CAGR by ~1.5pp (12.15% vs ~10.65%).
   Episode behavior (paper's core claim): the composite agreed with both
   single gates at 2008, 2020, and 2022; single gates fired many additional
   defensive episodes that proved to be false positives (breadth-only
   31.44% defensive time, HMM-only 20.08%, vs composite 12.88%).
   Observed (this implementation): composite MaxDD -45.1% (daily) / -40.3%
   (monthly) — deeper than paper's -23.14%; the gap is NOT a daily-vs-
   monthly artifact (monthly recompute still ~-40%). Likely causes: sample
   starts 2003-02 vs paper 2004-01; data vintage; defensive-leg timing.
   RED FLAG — hmm_only mode: 7.57% CAGR vs paper 11.22%. Annual attribution:
   2011 -32.0% (HMM missed the US-downgrade/European-debt bear — false
   negative while bullish into the drawdown); false-positive bear years
   2019 -6.5% and 2024 -3.9% (defensive during strong bull markets).
   Suspected cause: risk-off state identification (argmax vol / argmin return
   on standardized features) may differ from paper's; or the paper's HMM
   (different data/implementation) is simply better at 2011-type grinding
   bears. The composite is unaffected (AND rule masks it) but hmm_only
   should not be used standalone.
   Known hostile case: rapid V-shaped reversals where both gates confirm
   late and release late (defensive through the rebound leg).

6. WHERE TO FIND RESULTS
   - Paper map: data/paper_algorithm_map.csv (search strategy_breadth_hmm)
   - Data: data/country_etf_panel.parquet + data/country_etf_yields.parquet
     (built by data/pull_country_etf_panel.py)
   - This file's main(): python3 strategy_breadth_hmm.py [--years N]
     [--modes composite,breadth_only,hmm_only]

7. MAINTENANCE NOTE FOR AI AGENTS
   If you modify this strategy's logic, thresholds, universe, rebalance
   rules, or data sources, you MUST update the documentation sections
   above to match. Specifically:
   - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
   - New validation run -> update WHERE TO FIND RESULTS with new file paths
   - New drawdown episode observed -> append to DRAWDOWN ANATOMY
   - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
   - Source correction -> update SOURCE block and paper_algorithm_map.csv
"""

import os

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from regime_models import fit_gaussian_hmm, forward_filter
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "BIL",
        "EWA",
        "EWC",
        "EWD",
        "EWG",
        "EWH",
        "EWI",
        "EWJ",
        "EWL",
        "EWN",
        "EWP",
        "EWQ",
        "EWS",
        "EWT",
        "EWU",
        "EWW",
        "EWY",
        "EWZ",
        "EZA",
        "SPY",
        "TLT",
    ],
    "fmp": [],
    "fred": ["DTB3"],
    "parquet": ["country_etf_panel.parquet", "country_etf_yields.parquet"],
    "csv": ["fred_cache.csv"],
}

PANEL_CACHE = ensure_cache("country_etf_panel.parquet")
YIELDS_CACHE = ensure_cache("country_etf_yields.parquet")

# ============================================================
# Universe & registry — per-algorithm ticker roles
# ============================================================
UNIVERSE_19 = [
    "SPY",
    "EWC",
    "EWU",
    "EWG",
    "EWQ",
    "EWI",
    "EWP",
    "EWN",
    "EWD",
    "EWL",
    "EWJ",
    "EWA",
    "EWH",
    "EWS",
    "EWZ",
    "EWW",
    "EWY",
    "EWT",
    "EZA",
]

MODE_REGISTRY = {
    "composite": {
        "tickers": {"universe": list(UNIVERSE_19), "defensive_bond": "TLT", "cash_etf": "BIL"},
        "gate": "and",
    },
    "breadth_only": {
        "tickers": {"universe": list(UNIVERSE_19), "defensive_bond": "TLT", "cash_etf": "BIL"},
        "gate": "breadth",
    },
    "hmm_only": {
        "tickers": {"universe": list(UNIVERSE_19), "defensive_bond": "TLT", "cash_etf": "BIL"},
        "gate": "hmm",
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"BreadthHMMTactical": ["composite", "breadth_only", "hmm_only"]}

# Synthetic cash column name: leading underscore so the runner's ticker
# regex never mistakes it for a downloadable ticker.
CASH_COL = "_CASH"

N_HMM_STATES = 3
HMM_TRAIN_DAYS = 1260  # 5-year rolling window (paper)
HMM_MIN_TRAIN_DAYS = 252  # 1-year minimum before first fit [D2]
HMM_REFIT_EVERY = 252  # refit every 12 months (paper)


class BreadthHMMTactical(Algo):
    """Breadth-momentum + HMM composite gate on 19 country ETFs (Chua 2026)."""

    PRICE_TYPE = "absolute"

    # --------------------------------------------------------
    @classmethod
    def from_registry(cls, mode="composite", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown BreadthHMMTactical mode: {mode}")
        cfg = MODE_REGISTRY[mode].copy()
        cfg.update(kwargs)
        return cls(mode=mode, config=cfg, **cfg)

    # --------------------------------------------------------
    def __init__(self, mode="composite", tickers=None, config=None, **kwargs):
        super().__init__(**kwargs)
        self.config = dict(config) if config else {}
        self.tickers = dict(tickers) if tickers else dict(self.config.get("tickers", {}))
        if not self.tickers:
            raise ValueError("tickers dict (role -> ticker) is required.")
        self.mode = mode
        self.gate = self.config.get("gate", "and")
        self.universe = list(self.tickers.get("universe", UNIVERSE_19))
        self.bond = self.tickers.get("defensive_bond", "TLT")
        self.cash_etf = self.tickers.get("cash_etf", "BIL")
        self.n_refits_ = 0
        self._hmm_debug_ = []

    # --------------------------------------------------------
    # Data
    # --------------------------------------------------------
    def _load_panel(self):
        panel = pd.read_parquet(PANEL_CACHE)
        yields = pd.read_parquet(YIELDS_CACHE)
        # Dividend/split-adjusted closes for total returns; adjust opens too.
        close = panel["Adj Close"]
        raw_close = panel["Close"]
        factor = (close / raw_close).replace([np.inf, -np.inf], np.nan)
        opens = panel["Open"] * factor
        # Align yields to trading days (ffill over weekends/holidays).
        y = yields.reindex(close.index).ffill()
        return close, opens, y

    def _cash_returns(self, close):
        """Daily cash total-return gross: BIL where available, else DTB3."""
        bil = close[self.cash_etf]
        try:
            fred = pd.read_csv(os.path.join(os.path.dirname(PANEL_CACHE), "fred_cache.csv"), parse_dates=["DATE"])
            fred = fred.set_index("DATE").sort_index()
            dtb3 = fred["DTB3"].reindex(close.index).ffill() / 100.0
        except Exception:
            dtb3 = pd.Series(np.nan, index=close.index)
        synth = (1.0 + dtb3) ** (1.0 / 252.0)
        bil_gross = bil / bil.shift(1)
        cash_gross = bil_gross.where(bil.notna() & bil.shift(1).notna(), synth)
        return cash_gross.fillna(1.0)

    # --------------------------------------------------------
    # HMM features (daily, basket-level)
    # --------------------------------------------------------
    def _hmm_features(self, basket_close, yields):
        r1 = basket_close.pct_change()
        # 21-day realized vol, annualized
        vol21 = r1.rolling(21).std() * np.sqrt(252)
        r63 = basket_close / basket_close.shift(63) - 1.0
        roll_max = basket_close.rolling(126).max()
        dd126 = basket_close / roll_max - 1.0
        dtnx21 = yields["TNX_10Y"] - yields["TNX_10Y"].shift(21)
        slope = yields["TNX_10Y"] - yields["IRX_3M"]
        f = pd.DataFrame(
            {
                "ret1d": r1,
                "vol21": vol21,
                "ret63d": r63,
                "dd126": dd126,
                "dtnx21": dtnx21,
                "slope": slope,
            }
        )
        return f

    def _identify_risk_off(self, fit, mu, sd):
        """Risk-off = highest mean vol AND lowest mean return [D4].

        Evaluated on unstandardized training means (feature 0 = 1d return,
        feature 1 = 21d vol). Primary key: max vol; tie-break: min return.
        """
        m_orig = fit["means"] * sd + mu
        vol = m_orig[:, 1]
        ret = m_orig[:, 0]
        order_vol = np.argsort(-vol)  # descending vol
        # states achieving both max-vol and min-return, else max-vol
        best_vol = order_vol[0]
        cands = [k for k in range(len(vol)) if vol[k] == vol[best_vol] or np.isclose(vol[k], vol[best_vol])]
        # among top-vol states pick lowest return
        risk_off = min(cands, key=lambda k: ret[k])
        return int(risk_off)

    def _hmm_bear_probs(self, features, signal_dates, log_progress=False):
        """Filtered P(risk-off) at each month-end; causal walk-forward.

        Returns Series indexed by signal_dates (NaN where warmup insufficient).
        """
        X_all = features.values
        dates = features.index
        probs = pd.Series(np.nan, index=signal_dates, dtype=float)

        params = None
        mu_sd = None
        risk_off = None
        last_refit_pos = None

        for t in signal_dates:
            pos = dates.get_loc(t)
            # Refit if first or >= 12 months since last refit
            if params is None or (pos - last_refit_pos) >= HMM_REFIT_EVERY:
                start = max(0, pos - HMM_TRAIN_DAYS + 1)
                if pos - start + 1 < HMM_MIN_TRAIN_DAYS:
                    continue  # still in warmup; prob stays NaN
                Xtr = X_all[start : pos + 1]
                # drop rows with NaN features in training window
                ok = ~np.isnan(Xtr).any(axis=1)
                Xtr = Xtr[ok]
                if len(Xtr) < HMM_MIN_TRAIN_DAYS:
                    continue
                mu = Xtr.mean(axis=0)
                sd = Xtr.std(axis=0)
                sd[sd == 0] = 1.0
                Xs = (Xtr - mu) / sd
                init = None
                if params is not None:
                    # warm start from previous fit (means/covs live on the
                    # standardized scale of the OLD window; re-standardize
                    # is skipped — one cold restart is cheaper and safer)
                    init = None
                fit = fit_gaussian_hmm(Xs, N_HMM_STATES, n_restarts=3, max_iter=100, seed=pos, init=init)
                risk_off = self._identify_risk_off(fit, mu, sd)
                params = {k: fit[k] for k in ("pi", "A", "means", "covs")}
                mu_sd = (mu, sd)
                last_refit_pos = pos
                self.n_refits_ += 1
                if log_progress:
                    self._hmm_debug_.append((t.date(), risk_off, np.round((fit["means"] * sd + mu)[:, 1], 4).tolist()))
            if params is None:
                continue
            mu, sd = mu_sd
            # causal filter over trailing 252 days ending at t
            fstart = max(0, pos - 251)
            Xf = X_all[fstart : pos + 1]
            ok = ~np.isnan(Xf).any(axis=1)
            if ok.sum() < 21:
                continue
            Xf = (Xf[ok] - mu) / sd
            alpha = forward_filter(Xf, params["pi"], params["A"], params["means"], params["covs"])
            probs.loc[t] = float(alpha[-1, risk_off])
        return probs

    # --------------------------------------------------------
    # Monthly signals
    # --------------------------------------------------------
    def _compute_signals(self, close, opens, yields, log_progress=False):
        # Common valid period across the 19 (EZA binds from Feb 2003).
        px = close[self.universe].dropna()
        if len(px) < 500:
            raise ValueError("insufficient common history for 19-ETF basket")
        tlt_close = close[self.bond].reindex(px.index).ffill()
        tlt_open = opens[self.bond].reindex(px.index).ffill()
        # adjusted open for TLT via its adj factor
        cash_gross = self._cash_returns(close).reindex(px.index).fillna(1.0)

        # month-end signal dates: last trading day of each calendar month.
        # (NB: PeriodIndex.shift shifts time values, not positions, so
        # compare positionally via numpy.)
        per = px.index.to_period("M").values
        is_me = np.concatenate([per[:-1] != per[1:], [True]])
        sig_dates = px.index[is_me]

        # --- breadth gate: 6m momentum ---
        r6m = px / px.shift(126) - 1.0
        breadth = (r6m > 0).mean(axis=1)
        breadth_bear_me = breadth.loc[sig_dates] < 0.5

        # --- top-3 momentum sleeve ---
        top3 = r6m.rank(axis=1, ascending=False) <= 3

        # --- defensive asset: TLT 3m momentum ---
        tlt_r3m = tlt_close / tlt_close.shift(63) - 1.0
        use_tlt_me = (tlt_r3m.loc[sig_dates] > 0).fillna(False)

        # --- HMM gate ---
        hmm_bear_me = None
        if self.gate in ("and", "hmm"):
            basket = px.mean(axis=1)  # equal-weighted basket level
            feats = self._hmm_features(basket, yields.reindex(px.index))
            # features need their own warmup; first valid row defines start
            probs = self._hmm_bear_probs(feats, sig_dates, log_progress=log_progress)
            hmm_bear_me = (probs >= 0.5).fillna(False)

        # --- composite gate per mode ---
        if self.gate == "and":
            bear_me = breadth_bear_me & hmm_bear_me.reindex(breadth_bear_me.index).fillna(False)
        elif self.gate == "breadth":
            bear_me = breadth_bear_me
        elif self.gate == "hmm":
            bear_me = hmm_bear_me
        else:
            raise ValueError(f"unknown gate {self.gate}")

        # --- target weights at each signal date ---
        cols = self.universe + [self.bond, CASH_COL]
        W = pd.DataFrame(0.0, index=sig_dates, columns=cols)
        for t in sig_dates:
            if bear_me.loc[t]:
                if use_tlt_me.loc[t]:
                    W.loc[t, self.bond] = 1.0
                else:
                    W.loc[t, CASH_COL] = 1.0
            else:
                picks = top3.columns[top3.loc[t]].tolist()
                if picks:
                    W.loc[t, picks] = 1.0 / len(picks)
                else:
                    W.loc[t, CASH_COL] = 1.0  # no qualifiers -> cash
        return (
            px,
            opens,
            tlt_close,
            tlt_open,
            cash_gross,
            sig_dates,
            W,
            {
                "breadth_bear": breadth_bear_me,
                "hmm_bear": hmm_bear_me,
                "bear": bear_me,
                "use_tlt": use_tlt_me,
            },
        )

    # --------------------------------------------------------
    # B/X' with honest next-open execution (tco.py convention)
    # --------------------------------------------------------
    def _build_BX(self, px, opens, tlt_close, tlt_open, cash_gross, sig_dates, W):
        idx = px.index
        cols = list(W.columns)
        # daily target weights: explicit weights (incl. zeros) at signal
        # closes, ffill'd between signals. Pre-first-signal rows are 100%
        # cash (the honest starting position); they are trimmed below so no
        # warmup allocation ever appears in the output.
        B = pd.DataFrame(np.nan, index=idx, columns=cols)
        B.loc[sig_dates, cols] = W[cols].values
        first_sig = sig_dates[0]
        B.loc[idx < first_sig, CASH_COL] = 1.0
        B = B.ffill().fillna(0.0)

        # adjusted closes/opens for the 19 ETFs + TLT
        adj_close = px.copy()
        adj_close[self.bond] = tlt_close
        adj_open = opens.reindex(idx).reindex(columns=px.columns)
        adj_open[self.bond] = tlt_open

        # X': close-to-close by default; cash leg added
        X = adj_close.pct_change(fill_method=None).add(1.0)
        X[CASH_COL] = cash_gross.reindex(idx).fillna(1.0)

        # execution days: trading day right after each signal
        pos_of = {d: i for i, d in enumerate(idx)}
        for s in sig_dates:
            i = pos_of[s]
            if i + 1 >= len(idx):
                continue
            e = idx[i + 1]
            w_new = B.loc[s, cols].values.astype(float)
            w_old = B.loc[idx[i - 1], cols].values.astype(float) if i > 0 else np.zeros(len(cols))
            if w_new.sum() <= 0:
                continue
            # overnight relatives o_e = open[e]/close[s]; intraday c_e
            o_e = {}
            c_e = {}
            for j, c in enumerate(cols):  # noqa: B007 -- loop var name reused elsewhere in scope; rename not provably neutral
                if c == CASH_COL:
                    o_e[c] = float(cash_gross.loc[e]) ** 0.5  # split day
                    c_e[c] = float(cash_gross.loc[e]) ** 0.5
                else:
                    oo = adj_open.loc[e, c] if c in adj_open.columns else np.nan
                    cs = adj_close.loc[s, c] if c in adj_close.columns else np.nan
                    ce = adj_close.loc[e, c] if c in adj_close.columns else np.nan
                    o_e[c] = float(oo / cs) if np.isfinite(oo) and np.isfinite(cs) and cs != 0 else 1.0
                    c_e[c] = float(ce / oo) if np.isfinite(ce) and np.isfinite(oo) and oo != 0 else 1.0
            o_vec = np.array([o_e[c] for c in cols])
            c_vec = np.array([c_e[c] for c in cols])
            K = float(w_old @ o_vec)  # overnight on old portfolio; zero costs
            # X'[e,a] = 1 + K*(c_e[a]-1) + (K-1)  =>  rets[e] = K*(w.c_e) - 1
            for j, c in enumerate(cols):
                if w_new[j] > 0:
                    X.loc[e, c] = 1.0 + K * (c_vec[j] - 1.0) + (K - 1.0)
        X = X.fillna(1.0)
        # trim pre-signal warmup (kept above only so w_old is 100% cash on
        # the first execution day)
        B = B.loc[first_sig:]
        X = X.loc[first_sig:]
        return B[cols], X[cols]

    # --------------------------------------------------------
    def run(self, S, n_jobs=1, log_progress=True):
        close, opens, yields = self._load_panel()
        px, opens, tlt_close, tlt_open, cash_gross, sig_dates, W, diag = self._compute_signals(
            close, opens, yields, log_progress=log_progress
        )
        B, X = self._build_BX(px, opens, tlt_close, tlt_open, cash_gross, sig_dates, W)
        self._diag_ = diag
        self._sig_dates_ = sig_dates
        res = AlgoResult(X, B)
        self._last_result = res
        return res


# ============================================================
# Standalone smoke test / validation
# ============================================================
def main():
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--years", type=int, default=0)
    ap.add_argument("--modes", type=str, default="composite", help="comma-separated modes")
    args = ap.parse_args()

    modes = [m.strip() for m in args.modes.split(",")]
    for mode in modes:
        print(f"\n===== mode: {mode} =====")
        algo = BreadthHMMTactical.from_registry(mode)
        res = algo.run(None, log_progress=True)
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        # trim pre-allocation
        first = res.B.abs().sum(axis=1).gt(0).idxmax()
        rets = rets.loc[first:]
        eq = (1 + rets).cumprod()
        r = rets
        yrs = (eq.index[-1] - eq.index[0]).days / 365.25
        cagr = eq.iloc[-1] ** (1 / yrs) - 1
        vol = r.std() * np.sqrt(252)
        # Sharpe vs cash
        cash = res.X["_CASH"] - 1.0
        er = r - cash.reindex(r.index).fillna(0)
        sharpe = er.mean() / er.std() * np.sqrt(252) if er.std() > 0 else np.nan
        mdd = (eq / eq.cummax() - 1).min()
        d = algo._diag_["bear"]
        def_time = d.mean()
        print(f"{mode}: {eq.index[0].date()} -> {eq.index[-1].date()}")
        print(
            f"  CAGR {cagr:6.2%}  Vol {vol:6.2%}  Sharpe {sharpe:5.2f}  "
            f"MaxDD {mdd:6.2%}  defensive {def_time:5.1%}  "
            f"(HMM refits: {algo.n_refits_})"
        )
        if algo._diag_["hmm_bear"] is not None:
            hb = algo._diag_["hmm_bear"]
            bb = algo._diag_["breadth_bear"]
            print(f"  breadth-bear {bb.mean():5.1%}  hmm-bear {hb.mean():5.1%}")


if __name__ == "__main__":
    main()
