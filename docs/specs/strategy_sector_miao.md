# Implementation Spec — Online Ensemble Learning for Sector Rotation (Miao & Polak 2023)

**File:** `strategy_sector_miao.py` (class `MiaoOnlineEnsemble`)
**Source:** Miao & Polak (2023, rev Nov 2025), "Online Ensemble Learning for
Sector Rotation: A Gradient-Free Framework", arXiv 2304.09947 —
https://arxiv.org/abs/2304.09947
**Replication status:** labeled reconstruction (simplified; core MWUM
algorithm and portfolio formation implemented faithfully, features/models/
universe simplified). FORENSIC VERDICT (Oct 10, 2026): GENUINELY BROKEN as
a replication of the paper's claimed numbers — the failure is the feature
set, not the ensemble machinery (MWUM Eq. 6 verified by hand; all 8 models
have negative OOS R² on price-only features vs the paper's +0.5% to +1.1%
from 94 PPCA firm characteristics, which are unrecoverable).
**Spec scope:** the two registry modes. `main()` is a validation/plot
harness (out of scope).

## 1. Modes

| Mode | Rule |
|---|---|
| `miao_top1` | Long-only top-decile sector (paper's "Top 5" mapped to top-1 of 11) |
| `miao_longshort` | Long top-1 / short bottom-1 (paper's "Top-Bottom" spread; the paper reports only a return spread, no traded L/S portfolio — the mode is a builder extrapolation) |

Per-mode parameters (`MIAO_MODE_REGISTRY`): both share the identical 11-sector
`tiggers` dict (see §2); they differ only in `long_short` (False / True) and
`label`/`citation`.

Key constants: `TRAIN_MONTHS = 120`, `ETA_GRID = [0.01, 0.05, 0.10, 0.25, 0.50, 1.0]`,
`W_FLOOR = 1e-8`.

## 2. Universe (exact tickers and roles)

| Role | Ticker |
|---|---|
| materials | XLB |
| energy | XLE |
| financials | XLF |
| industrials | XLI |
| technology | XLK |
| staples | XLP |
| utilities | XLU |
| healthcare | XLV |
| discretionary | XLY |
| realestate | XLRE |
| comms | XLC |

Paper used ~50 SIC-2 industries (Top-5/Bottom-5 buckets); our 11 sectors map
top/bottom decile → top-1 / bottom-1.

## 3. Data inputs and point-in-time timing

- **Sector prices:** daily closes from `data/sector_etf_prices_11.parquet`
  (self-loaded in `_load_sector_prices`; when a runner frame is supplied it
  is used as-is).
- **Signal calendar:** month-ends are the actual last trading day of each
  calendar month (`trading_calendar.month_end(..., "last")`); the final `Bm`
  index is then remapped so every signal date is a real trading day (last
  tradable day of the month).
- **Features** (per sector, at each month-end, no lookahead): `mom_12_1`
  (12−1 momentum), `mom_6`, `mom_3`, `rev_1` (1-month return), `vol_20`,
  `vol_60` (annualized from daily), `dist_200` (distance from 200-day MA),
  `dd_252` (252-day drawdown depth). Paper used 94 firm characteristics via
  PPCA (no firm-level panel available) — the central labeled deviation.

## 4. Model set (8 models, fixed hyperparameters, seed 42)

| Key | Model |
|---|---|
| ols | LinearRegression |
| ridge | StandardScaler + Ridge(alpha=1.0) |
| lasso | StandardScaler + Lasso(alpha=0.001, max_iter=5000) |
| pcr | StandardScaler + PCA(n_components=3) + LinearRegression |
| rf | RandomForestRegressor(200 trees, max_depth=5, min_samples_leaf=5) |
| gbrt | GradientBoostingRegressor(100, max_depth=3, learning_rate=0.05) |
| mlp1 | StandardScaler + MLP(32,), max_iter=2000 |
| mlp2 | StandardScaler + MLP(32,16), max_iter=2000 |

(Paper: 16 trained, effectively 10 in the ensemble — OLS and NN<6 dropped;
hyperparameters via 5-fold CV. Ours: fixed hyperparameters, no CV.)

## 5. Ensemble training and MWUM (per sector)

**Annual refits:** for calendar year y, train on the 120 months ending
Dec y−1 (`train_end = Dec 31, y−1`, `train_start = train_end − 119 months`);
design rows are features at month t → target = return t→t+1
(`rets_m.shift(-1)`); need ≥ 60 fully-valid rows or the sector is skipped
for the year. Forecasts are produced for each test month in year y whose
feature row is complete.

**MWUM weight path (paper's Algorithm + Eq. 6), per sector:**
- p(t) = w(t)/Σw(t); ensemble forecast f_ens = p · fhat.
- σ² = trailing 60-month return variance; skip the month if non-finite or ≤ 0.
- gain m = [1 − (r_t − fhat)²/σ²] − fhat·(f_ens − fhat)/σ² (exploitation +
  exploration row-sum simplification).
- w(t+1) = max(w(t)·(1 + η·m), 1e-8).
- **Adaptive η:** from ETA_GRID, re-simulate the trailing-12-month ensemble
  under each η and pick the η maximizing ensemble OOS R²
  (1 − mean(err²)/mean(r²)); needs ≥ 6 valid of the last 12 months.
  Default η = 0.10.

**Ensemble forecast:** at month-end t,
`ens(t,s) = Σ_l w_l(t,s) · fhat_l(t,s)` (MWUM state × model forecasts),
requiring both fully non-NaN.

## 6. Portfolio construction

- At each month-end: sort sectors descending on the ensemble forecast;
  need **≥ 5** non-NaN sectors or the month is skipped.
- `miao_top1`: top-1 → 100%.
- `miao_longshort`: top-1 → +0.5, bottom-1 → −0.5.
- No costs in the weight path; costs enter via `res.fee = 0.0002` (2 bps,
  house convention) on the `<mode>_net` twins only (fee twins,
  2026-11-20); the plain modes declare `res.fee = 0` and are GROSS.
  Convention A: `B_d[t]` decided at close t, runner's
  `B.shift(1)` applies the one-day lag.

## 7. Warmup and start of track record

- **Warmup ≈ 120 months** (trailing training window) plus 60 months of return
  history for σ²; in practice the first forecasts require ~120 months of
  month-end history before the first annual refit year. Annual refits keep
  the training window trailing (paper: expanding from 1957).
- Skipped months (incomplete features, <5 ranked sectors, model-fit
  failures) stay flat (weights 0).

## 8. Panel contract

- **Does NOT override `Algo.prepare_panel`.** `run(S)` delegates directly to
  `run_daily_direct(S)`; NaN-aware per-sector features are the eligibility
  mechanism, and the docstring explicitly says stripping would discard
  pre-XLRE/XLC history. Relies on the runner handing the full untrimmed
  panel; in standalone use it self-loads the parquet.

## 9. Rebalance schedule and execution timing

- **Monthly.** Ensemble forecasts at month-end → positions for the next
  month (features at t predict t→t+1). Weights forward-filled on the daily
  index between signals.

## 10. Costs

- 2 bps via `res.fee = 0.0002` (house convention) on the `<mode>_net`
  twins only (fee twins, 2026-11-20); the plain modes are GROSS
  (`res.fee = 0`). Paper tested 5/10/15 bps per unit turnover.

## 11. Reference figures (validation — DO NOT REPLICATE)

- Paper headline (Top-5 EW, 1987–2021): **14.15% / 0.657 / −52.33%**, with a
  +7.54%/yr Top-Bottom return spread (spread only — no traded L/S portfolio).
- Forensic replication on the paper's universe/construction (French 48 EW,
  2015–2021): **4.10% / 0.156 / −46.76%**, spread −1.19%/yr — does NOT
  replicate. (Different universe from our two modes, but the diagnostic
  stands: all 8 price-feature models have negative OOS R², −0.03 to −3.1,
  vs the paper's +0.5% to +1.1%.)
- **Own-mode numbers (miao_top1 / miao_longshort) are NOT recorded in the
  docstring — re-run before quoting.**

## 12. Known deviations and ambiguity flags

1. Universe 11 SPDR sectors vs paper's ~50 SIC-2 industries (labeled).
2. Features: 8 trailing price/stat features vs the paper's 94 PPCA firm
   characteristics — **the identified cause of the replication failure**
   (forensic: plain 12−1 momentum on the same universe gets 13.54%/0.58
   with +5.19% spread, proving the universe is fine and the models are the
   problem).
3. Model set/hyperparameters/training window/σ² all simplified per §4–§5
   (documented).
4. `miao_longshort` is a builder extrapolation (the paper has no traded
   L/S portfolio) — documented.
5. **FLAG:** `res.fee` is set but the file also has no explicit turnover
   series; and per the code-vs-docstring rule, the forensics above are the
   authority on expected performance — do not present this as a working
   replication.

## 13. Pseudocode

```
INPUT: daily closes for 11 sectors
month-ends = actual last trading day of each month
features(s, t) for t in month-ends: [mom_12_1, mom_6, mom_3, rev_1,
    vol_20, vol_60, dist_200, dd_252]      # price-only; paper used 94 PPCA chars
for each calendar year y:
    train = 120 months ending Dec(y-1); target = return t->t+1
    for each sector s with >=60 valid rows:
        fit 8 models on (features, target)
        forecast each test month t in year y (complete feature row only)
for each sector s:
    w = uniform over 8 models; eta = 0.10
    for each month t (chronological):
        if fhat or r_t invalid, or sigma2(60m) invalid: skip
        p = w/sum(w); f_ens = p.fhat
        m = [1-(r_t-fhat)^2/s2] - fhat*(f_ens-fhat)/s2     # Eq. 6
        store p as weights at t
        w = max(w*(1+eta*m), 1e-8)
        eta = argmax over ETA_GRID of trailing-12m ensemble OOS R^2
for each month-end t:
    ens(t,s) = sum_l w_l(t,s)*fhat_l(t,s); need >=5 valid sectors
    rank descending
    miao_top1:      w[top] = 1.0
    miao_longshort: w[top] = +0.5, w[bottom] = -0.5
remap signal dates to last trading day of month; ffill to daily
next-trading-day execution (Convention A); 2bps costs on _net modes, 0 on plain modes
```
