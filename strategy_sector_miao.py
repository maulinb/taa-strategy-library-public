#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper/site: Miao & Polak (2023, rev Nov 2025), "Online Ensemble Learning
    for Sector Rotation: A Gradient-Free Framework", arXiv 2304.09947
  - URL: https://arxiv.org/abs/2304.09947
  - Status: labeled reconstruction (simplified; core MWUM algorithm and
    portfolio formation implemented faithfully, features/models/universe
    simplified - see ASSUMPTIONS). FORENSIC VERDICT (Oct 10, 2026):
    GENUINELY BROKEN as a replication of the paper's claimed numbers.
    The MWUM ensemble machinery IS implemented and functional (Eq. 6 gain
    verified by hand; weights adapt strongly in synthetic tests), refuting
    the "missing ensemble" theory. The failure is the FEATURE SET: our 8
    price/stat features give ALL 8 models NEGATIVE OOS R^2 (-0.03 to -3.1
    on French 48, 2015-2021), vs the paper's +0.5% to +1.1% from 94 PPCA
    firm characteristics (Table 1). The 94 characteristics are
    UNRECOVERABLE (no firm-level panel). On the paper's universe (French 48
    EW) with the paper's construction (monthly top-5 EW): 4.10%/0.156/
    -46.76% with NO Top-Bottom spread (-1.19%/yr), vs claimed 14.15%/
    0.657/-52.33% with +7.54% spread. Plain 12-1 momentum on the same
    universe gets 13.54%/0.58 with +5.19% spread - proving the universe is
    fine and the models are the problem.
  - What we implemented: gradient-free online ensemble via the Multiplicative
    Weights Update Method with the paper's exploitation+exploration gain
    (Eq. 6), adaptive learning rate chosen on trailing 12m OOS performance;
    monthly quantile sort of sectors on ensemble forecasts; long-only top
    bucket and market-neutral top-minus-bottom
  - Deviations: 11 SPDR sector ETFs (paper: ~50 SIC-2 industries); per-sector
    trailing price/stat features (paper: 94 firm characteristics aggregated
    via PPCA - no firm-level panel available); 8-model heterogeneous set
    (paper: 16 models trained, effectively 10 in the ensemble after dropping
    OLS and NN with <6 layers: PCR, LASSO, RF, GBRT, NN6-NN11);
    trailing-120m training window with annual refits (paper: expanding from
    1957, annual refits); sigma2 = trailing 60m return variance (paper:
    bootstrap within rolling window); fixed hyperparameters (paper: 5-fold CV)
  - Validation: paper Top-5 EW 14.15% / 0.657 / -52.33% (1987-2021);
    ours will differ - different universe, features, window (documented).
    Forensic replication on French 48 (paper's universe/construction):
    4.10%/0.156/-46.76%, spread -1.19%/yr (2015-2021) - DOES NOT REPLICATE.

Online Ensemble Learning for Sector Rotation (Miao & Polak 2023)
================================================================
Gradient-free online ensemble of heterogeneous forecasting models.
Each sector gets its own ensemble; model weights update monthly by the
Multiplicative Weights Update Method (MWUM):

  p(t)   = w(t) / sum(w(t))                      (normalized weights)
  gain   m_l(t) = [1 - (r_t - fhat_{l,t})^2/s2_t]
                - fhat_{l,t} * (f_t - fhat_{l,t}) / s2_t   (Eq. 6)
           exploitation: rewards accuracy vs return variance s2_t
           exploration:  penalizes redundancy, rewards complementary
                         forecasts (row-sum of the paper's R~ matrix)
  update w(t+1) = w(t) * (1 + eta * m(t))         (clipped at 1e-8)

Learning rate eta is chosen adaptively each month from a grid, maximizing
trailing-12m ensemble OOS R^2 (paper's feasible eta* rule).

Portfolio formation (paper Sec. 4): each month, sort sectors ascending on
the ensemble forecast into quantile buckets ("Bottom 5" ... "Top 5" of ~50
sectors, i.e. top/bottom deciles). Headline = long-only "Top 5"
(14.15%/0.657/-52.33% EW, 1987-2021, net of 5/10/15bps). Table 2 reports a
"Top-Bottom" RETURN SPREAD (7.54%/yr) but NO traded long-short portfolio -
our miao_longshort mode is a builder extrapolation, not a paper claim.

Our mapping: 11 sectors -> top/bottom decile ~= top-1 / bottom-1.

Modes:
  miao_top1       - long-only top-decile sector (paper's "Top 5")
  miao_longshort  - long top-1 / short bottom-1 (paper's "Top-Bottom")
  miao_top1_net / miao_longshort_net - same rules, net of the 2bp house
    cost (2026-11-20 fee twins, Maulin's direction; the plain modes are
    gross, res.fee = 0).

ALGORITHM INTUITION:
  No single forecasting model dominates across sectors and regimes; the
  MWUM ensemble tracks the currently-best models by recent OOS R^2 while
  the exploration term keeps diversifying (non-redundant) models alive.
  Sector returns are more predictable than single stocks, so the ensemble
  forecast ranks sectors well enough that the top bucket compounds.

WHEN IT WORKS:
  Persistent cross-sectional dispersion with stable feature-return links
  (the paper shows monotonic bucket returns incl. COVID). Adaptive
  reweighting helps when leadership rotates between model families.
  FORENSIC NOTE: the paper's edge comes from 94 PPCA firm characteristics
  (Table 1: models get +0.5% to +1.1% OOS R^2). Our price-only features do
  NOT replicate this - all 8 models have negative OOS R^2. Do not expect
  paper-like performance from this implementation.

WHEN IT DOESN'T:
  Feature set here is purely price/statistical - in macro-driven markets
  (2022) all features point the same way and ranking is noise; single-name
  concentration (top-1 of 11) raises idiosyncratic risk vs the paper's
  top-5-of-50; ML edge decays as in the paper's own persistence checks.
  More fundamentally: without the 94 characteristics, the models cannot
  predict returns (negative OOS R^2), so the MWUM ensemble weights noise.

PAPER-UNIQUE ITEMS:
  MWUM with exploitation+exploration gain (Eq. 6); adaptive eta from grid
  on trailing 12m OOS; sector-specific ensembles; 5-fold CV hyperparameter
  tuning (we use fixed hyperparameters); quantile buckets Bottom-5/41-55/
  21-40/6-20/Top-5 of ~50 sectors; costs tested at 5/10/15 bps per pct
  turnover. Training 1957-1986, OOS 1987-2021. Ensemble = 10 models:
  PCR, LASSO, RF, GBRT, NN6-NN11 (16 trained; OLS and NN<6 excluded -
  OLS "often yields negative OOS R^2"). Table 1 OOS R^2: +0.5% to +1.1%
  for the 10 models; our 8 price-feature models: ALL NEGATIVE (-0.03 to
  -3.1). The paper cites NO dependency on the other 11 forensic strategies
  (refs are MWUM theory, Gu-Kelly-Xiu, Rapach industry predictability).

DRAWDOWN ANATOMY:
  - Episode: paper Top-5 EW MaxDD -52.33% (1987-2021)
    Cause: concentrated long-only sector bucket rides market drawdowns
      (2008 GFC, 2020 COVID) with amplified sector beta
    Mechanism: ranking can't dodge systematic risk; no defensive rule
    Recovery: with the market rebound
    Lesson: the long-only bucket is a leveraged market bet in stress;
      the L/S variant is the drawdown control. [reported by source]
  - Episode: [not yet observed in our run - fill after validation]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename)
  - Strategy-specific: ~/workspace/sector_build/map_rows_E.csv
  - Forensic replication (Oct 10, 2026): /tmp/miao_forensic.py (MWUM on
    French 48 EW, 2015-2021 OOS, expanding from 1957); results:
    /tmp/miao_forensic_ew3.log (Top5 4.10%/0.156/-46.76%, spread -1.19%);
    model diagnostics: /tmp/miao_model_diag.log (all 8 models negative
    OOS R^2); momentum control: /tmp/miao_mom_check.log (12-1 momentum
    Top5 13.54%/0.58, spread +5.19% - universe is fine)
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

import os

import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Lasso, LinearRegression, Ridge
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "XLB",
        "XLC",
        "XLE",
        "XLF",
        "XLI",
        "XLK",
        "XLP",
        "XLRE",
        "XLU",
        "XLV",
        "XLY",
    ],
    "fmp": [],
    "fred": [],
    "parquet": ["sector_etf_prices_11.parquet"],
    "csv": [],
}

CITATIONS = {
    "MiaoPolak": (
        "Miao & Polak (2023, rev 2025), 'Online Ensemble Learning "
        "for Sector Rotation: A Gradient-Free Framework', "
        "arXiv:2304.09947. Simplified reconstruction."
    ),
}

ASSUMPTIONS = [
    "A1: MWUM ensemble exactly per paper: p=w/sum(w), gain = Eq.6 "
    "(exploitation + exploration row-sum simplification), "
    "w <- w*(1+eta*m) clipped at 1e-8; eta adaptive from grid on "
    "trailing-12m ensemble OOS R^2 (paper's feasible eta*).",
    "A2: Universe 11 SPDR sectors (paper: ~50 SIC-2 industries); "
    "top/bottom decile -> top-1/bottom-1 of 11 (paper: Top-5/Bottom-5).",
    "A3: Features are per-sector trailing price/stat features (12-1/6m/3m "
    "momentum, 1m reversal, 20d/60d vol, dist from 200d MA, 252d DD depth); "
    "paper uses 94 firm characteristics via PPCA (no firm panel available).",
    "A4: 8 models (OLS/Ridge/LASSO/PCR/RF/GBRT/MLP1/MLP2); paper: 16 "
    "(effectively 10 after dropping OLS and NN<6). Fixed hyperparameters "
    "(paper: 5-fold CV). Trailing-120m window, annual refits (paper: "
    "expanding from 1957). sigma2 = trailing-60m return variance (paper: "
    "bootstrap in rolling window).",
    "A5: Monthly month-end signals, next-open execution, 2bps costs (house); no zero-filling through warmup.",
]

HERE = os.path.dirname(os.path.abspath(__file__))
SECTOR_PARQUET = os.path.join(HERE, "data", "sector_etf_prices_11.parquet")

MIAO_MODE_REGISTRY = {
    "miao_top1": {
        # Per-algorithm ticker roles - logic reads tickers ONLY via
        # self.config["tickers"]; no ticker literals in Algo logic.
        "tickers": {
            "materials": "XLB",
            "energy": "XLE",
            "financials": "XLF",
            "industrials": "XLI",
            "technology": "XLK",
            "staples": "XLP",
            "utilities": "XLU",
            "healthcare": "XLV",
            "discretionary": "XLY",
            "realestate": "XLRE",
            "comms": "XLC",
        },
        "long_short": False,
        "label": "Miao-Polak MWUM ensemble, long-only top-decile sector",
        "citation": ("Miao & Polak (2023), arXiv:2304.09947; simplified reconstruction."),
    },
    "miao_longshort": {
        "tickers": {
            "materials": "XLB",
            "energy": "XLE",
            "financials": "XLF",
            "industrials": "XLI",
            "technology": "XLK",
            "staples": "XLP",
            "utilities": "XLU",
            "healthcare": "XLV",
            "discretionary": "XLY",
            "realestate": "XLRE",
            "comms": "XLC",
        },
        "long_short": True,
        "label": "Miao-Polak MWUM ensemble, L/S top-1 minus bottom-1",
        "citation": ("Miao & Polak (2023), arXiv:2304.09947; simplified reconstruction."),
    },
}

# Fee twins (2026-11-20, Track 5, Maulin's direction): every fee-charging
# mode ships as `<mode>_net` with the declared 2bp cost applied; the plain
# mode is gross (res.fee = 0). The twin shares the base config exactly —
# only `net_of_fee` / `base_mode` differ — so the rule is identical and
# only the cost accounting changes. __init__ normalizes to base_mode.
for _m in list(MIAO_MODE_REGISTRY):
    MIAO_MODE_REGISTRY[_m + "_net"] = dict(MIAO_MODE_REGISTRY[_m], net_of_fee=True, base_mode=_m)

TRAIN_MONTHS = 120
ETA_GRID = [0.01, 0.05, 0.10, 0.25, 0.50, 1.0]
W_FLOOR = 1e-8


def _make_models(seed=42):
    return [
        ("ols", LinearRegression()),
        ("ridge", make_pipeline(StandardScaler(), Ridge(alpha=1.0))),
        ("lasso", make_pipeline(StandardScaler(), Lasso(alpha=0.001, max_iter=5000))),
        ("pcr", make_pipeline(StandardScaler(), PCA(n_components=3), LinearRegression())),
        ("rf", RandomForestRegressor(n_estimators=200, max_depth=5, min_samples_leaf=5, random_state=seed, n_jobs=1)),
        ("gbrt", GradientBoostingRegressor(n_estimators=100, max_depth=3, learning_rate=0.05, random_state=seed)),
        (
            "mlp1",
            make_pipeline(StandardScaler(), MLPRegressor(hidden_layer_sizes=(32,), max_iter=2000, random_state=seed)),
        ),
        (
            "mlp2",
            make_pipeline(
                StandardScaler(), MLPRegressor(hidden_layer_sizes=(32, 16), max_iter=2000, random_state=seed)
            ),
        ),
    ]


def _sector_features(px):
    """Per-sector trailing features at each month-end (no lookahead)."""
    px_m = month_end(px[px.notna().any(axis=1)], "last")
    feats = {}
    for s in px.columns:
        p = px[s]
        pm = px_m[s]
        f = pd.DataFrame(index=px_m.index)
        f["mom_12_1"] = pm.shift(1).pct_change(11)  # 12-1 momentum
        f["mom_6"] = pm.pct_change(6)
        f["mom_3"] = pm.pct_change(3)
        f["rev_1"] = pm.pct_change(1)  # 1m reversal leg
        r_d = p.pct_change()
        f["vol_20"] = month_end(r_d.rolling(20).std(), "last") * np.sqrt(252)
        f["vol_60"] = month_end(r_d.rolling(60).std(), "last") * np.sqrt(252)
        ma200 = month_end(p.rolling(200).mean(), "last")
        f["dist_200"] = pm / ma200 - 1.0
        f["dd_252"] = pm / month_end(p.rolling(252).max(), "last") - 1.0
        feats[s] = f
    return feats, px_m


class MiaoOnlineEnsemble(Algo):
    """Miao & Polak (2023) gradient-free online ensemble, simplified."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="miao_top1", **kwargs):
        super().__init__(**kwargs)
        entry = MIAO_MODE_REGISTRY[mode]
        self.net_of_fee = bool(entry.get("net_of_fee", False))
        # Fee twins (2026-11-20): `<mode>_net` charges the declared 2bp
        # cost; the plain mode is gross. Engine sees the base mode/config.
        self.mode = entry.get("base_mode", mode)
        self.config = dict(MIAO_MODE_REGISTRY[self.mode])
        tickers = self.config["tickers"]
        self.tickers = list(tickers.values())
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode="miao_top1", **kwargs):
        return cls(mode=mode, **kwargs)

    def _ensemble_forecasts(self, feats, px_m):
        """Annual refits + monthly MWUM ensemble forecasts per sector."""
        rets_m = px_m.pct_change()
        months = px_m.index
        # storage: forecasts[sector] = DataFrame(months x models)
        fcasts = {s: pd.DataFrame(np.nan, index=months, columns=[n for n, _ in _make_models()]) for s in self.tickers}
        years = sorted(set(months.year))
        for y in years:
            train_end = pd.Timestamp(y - 1, 12, 31)
            train_start = train_end - pd.DateOffset(months=TRAIN_MONTHS - 1)
            test_months = [m for m in months if m.year == y and m > train_end]
            if not test_months:
                continue
            for s in self.tickers:
                f = feats[s]
                # training rows: features at t -> return t->t+1
                pd.DataFrame({"feat_ok": f.notna().all(axis=1)}, index=months)
                Xtr = f.loc[train_start:train_end]
                ytr = rets_m[s].loc[train_start:train_end].shift(-1)
                ok = Xtr.notna().all(axis=1) & ytr.notna()
                if ok.sum() < 60:
                    continue
                Xa, ya = Xtr.loc[ok].values, ytr.loc[ok].values
                for name, mdl in _make_models():
                    try:
                        mdl.fit(Xa, ya)
                    except Exception as e:
                        print(f"  [sector_miao] model {name} fit failed for {s} ({e}); skipping model")
                        continue
                    for tm in test_months:
                        if tm not in f.index or f.loc[tm].isna().any():
                            continue
                        try:
                            fcasts[s].loc[tm, name] = float(mdl.predict(f.loc[tm].values.reshape(1, -1))[0])
                        except Exception as e:
                            print(f"  [sector_miao] predict failed for {s}/{name} at {tm} ({e}); skipping forecast")
                            continue
        return fcasts, rets_m

    def _mwum_weights(self, fcasts, rets_m):
        """Monthly MWUM weight paths per sector (paper's Algorithm + Eq. 6)."""
        months = rets_m.index
        models = list(fcasts[self.tickers[0]].columns)
        L = len(models)
        wpath = {}
        for s in self.tickers:
            F = fcasts[s][models]
            r = rets_m[s]
            w = pd.DataFrame(np.nan, index=months, columns=models)
            wgt = np.ones(L) / L
            eta_star = 0.10
            # rolling state for adaptive eta: trailing 12m ensemble OOS R2
            ens_err_hist, r_hist = [], []
            for t in months:
                fhat = F.loc[t].values
                rt = r.loc[t]
                if np.isnan(fhat).any() or pd.isna(rt):
                    continue
                p = wgt / wgt.sum()
                f_ens = float(p @ fhat)
                s2 = r.loc[:t].iloc[-60:].var()
                if not np.isfinite(s2) or s2 <= 0:
                    continue
                # gain Eq. 6: exploitation + exploration (row-sum of R~)
                exploit = 1.0 - (rt - fhat) ** 2 / s2
                explore = fhat * (f_ens - fhat) / s2
                m = exploit - explore
                w.loc[t] = p
                # update for next month with current eta*
                wgt = np.maximum(wgt * (1.0 + eta_star * m), W_FLOOR)
                # adaptive eta*: pick eta maximizing trailing-12m ensemble R2
                ens_err_hist.append((rt - f_ens) ** 2)
                r_hist.append(rt**2)
                if len(ens_err_hist) >= 12:
                    best, best_r2 = eta_star, -np.inf
                    # re-simulate trailing 12m ensemble under each eta
                    F12 = F.loc[t - pd.DateOffset(months=12) : t][models].values
                    r12 = r.loc[t - pd.DateOffset(months=12) : t].values
                    ok12 = ~(np.isnan(F12).any(axis=1) | np.isnan(r12))
                    if ok12.sum() >= 6:
                        F12, r12 = F12[ok12], r12[ok12]
                        s2_12 = max(r12.var(), 1e-12)
                        for eta in ETA_GRID:
                            g = np.ones(L) / L
                            errs = []
                            for k in range(len(r12)):
                                pk = g / g.sum()
                                fk = float(pk @ F12[k])
                                errs.append((r12[k] - fk) ** 2)
                                mk = (1.0 - (r12[k] - F12[k]) ** 2 / s2_12) - F12[k] * (fk - F12[k]) / s2_12
                                g = np.maximum(g * (1.0 + eta * mk), W_FLOOR)
                            r2 = 1.0 - np.mean(errs) / max(np.mean(r12**2), 1e-12)
                            if r2 > best_r2:
                                best, best_r2 = eta, r2
                        eta_star = best
            wpath[s] = w
        return wpath

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        tickers = self.tickers
        px = prices_daily[tickers].dropna(how="all")
        feats, px_m = _sector_features(px)
        fcasts, rets_m = self._ensemble_forecasts(feats, px_m)
        wpath = self._mwum_weights(fcasts, rets_m)

        models = list(fcasts[tickers[0]].columns)
        ens = pd.DataFrame(np.nan, index=px_m.index, columns=tickers)
        for s in tickers:
            F = fcasts[s][models]
            W = wpath[s]
            ok = F.notna().all(axis=1) & W.notna().all(axis=1)
            ens.loc[ok, s] = (F.loc[ok].values * W.loc[ok].values).sum(axis=1)

        # monthly quantile sort -> top/bottom decile (~1 of 11)
        Bm = pd.DataFrame(0.0, index=px_m.index, columns=tickers)
        for me in px_m.index:
            row = ens.loc[me].dropna()
            if len(row) < 5:
                continue
            ranked = row.sort_values(ascending=False)
            top = ranked.index[0]
            bot = ranked.index[-1]
            if self.config["long_short"]:
                Bm.loc[me, top] = 0.5
                Bm.loc[me, bot] = -0.5
            else:
                Bm.loc[me, top] = 1.0

        # Signal dates: calendar month-ends -> last tradable day of the month
        # (signal dates must be real trading days).
        _td = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        _td_by_p = pd.Series(_td.values, index=_td.to_period("M"))
        Bm.index = pd.DatetimeIndex(
            [_td_by_p.get(p, d) for d, p in zip(Bm.index, Bm.index.to_period("M"), strict=True)]
        )

        combined = Bm.index.union(px.index).sort_values()
        B_d = Bm.reindex(combined).ffill().reindex(px.index)
        valid = B_d.abs().sum(axis=1) > 1e-12
        B_d = B_d.where(valid, 0.0)

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        # Fee twins (2026-11-20): only `<mode>_net` charges the 2bp
        # house cost; the plain mode is gross (res.fee = 0).
        res.fee = 0.0002 if self.net_of_fee else 0.0  # 2bps, house convention
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # Direct delegation (no strip): NaN-aware per-sector features;
        # stripping would discard pre-XLRE/XLC history.
        return self.run_daily_direct(S)


MODE_REGISTRY = {k: MiaoOnlineEnsemble for k in MIAO_MODE_REGISTRY}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"MiaoOnlineEnsemble": ["miao_top1", "miao_longshort", "miao_top1_net", "miao_longshort_net"]}


def _load_sector_prices():
    return pd.read_parquet(SECTOR_PARQUET)


def main():
    from utils_plotting import compute_stats, plot_standard_dashboard

    print("Loading sector prices...")
    px = _load_sector_prices()
    for mode in MIAO_MODE_REGISTRY:
        algo = MiaoOnlineEnsemble.from_registry(mode)
        res = algo.run_daily_direct(px)
        port = (res.B * (res.X - 1)).sum(axis=1)
        first = (res.B.abs().sum(axis=1) > 1e-12).idxmax()
        equity = (1 + port).cumprod().loc[first:]
        stats = compute_stats(equity)
        print(
            f"{mode:18s} {first.date()} -> {equity.index[-1].date()}  "
            f"{stats['CAGR']:6.2%} / {stats['Sharpe']:.2f} / {stats['MaxDD']:7.2%}"
        )
        # 1/N sector benchmark (NaN-aware: XLRE starts 2015)
        bench_rets = px.pct_change(fill_method=None).mean(axis=1, skipna=True)
        bench = (1 + bench_rets.fillna(0.0)).cumprod().loc[first:]
        try:
            plot_standard_dashboard(
                equity, bench, port.loc[first:], res.B.loc[first:], title=f"Miao-Polak Online Ensemble ({mode})"
            )
        except Exception as e:
            # numpy>=2 compat (matplotlib fill_between vs np.row_stack) is
            # handled centrally in utils_plotting; this is a last-resort guard.
            print(f"  [plot skipped: {type(e).__name__}]")


if __name__ == "__main__":
    main()
