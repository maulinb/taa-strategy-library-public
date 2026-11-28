# Implementation Spec — Engle-Granger Pair Trading

**File:** `strategy_pairtrade.py` (class `PairTrade`)
**Source:** je-suis-tm/quant-trading, "Pair trading backtest.py"
(https://github.com/je-suis-tm/quant-trading), 2018. Implements the
Engle-Granger two-step cointegration test (Engle & Granger 1987):
regress Y on X, ADF-test the residuals for stationarity. No published
CAGR/Sharpe to validate against.
**Replication status:** LABELED RECONSTRUCTION — faithful port of the EG
two-step + z-score rules to the library framework with next-day execution.
**Spec scope:** `PAIR_MODE_REGISTRY` (aliased as `MODE_REGISTRY`) and its
three modes. Deviations from the original: (1) next-day execution — the
original trades at the signal close; (2) simplified — skip the ECM
adjustment-coefficient check; require ADF p ≤ 0.05 only; (3) no leverage;
50/50 dollar-neutral.

## 1. Modes

| Mode | Pair (a / b) | Description |
|---|---|---|
| `pair_spy_qqq` | SPY / QQQ | EG cointegration on the equity-index pair |
| `pair_gld_xle` | GLD / XLE | EG cointegration on the real-assets pair (gold/energy) |
| `pair_spy_uso` | SPY / USO | EG cointegration on the equity/energy pair |

All three modes share identical parameters and rules; only the pair differs.

### Per-mode parameter table

| Parameter | all modes |
|---|---|
| `window` | 250 trading days (rolling EG estimation window, ~1y) |
| `entry_z` | 1.0 (z-score entry threshold; NOT the common 2.0) |
| exit | z = 0 (full convergence; no profit target) |
| ADF threshold | p ≤ 0.05 (`adfuller(resid, maxlag=1)`) |
| `min_history_months` | 12 (constructor) |

## 2. Universe (exact tickers and roles)

**Roles (per-algorithm, from `PAIR_MODE_REGISTRY[mode]["tickers"]`):**

| Role | `pair_spy_qqq` | `pair_gld_xle` | `pair_spy_uso` | Meaning |
|---|---|---|---|---|
| `a` | SPY | GLD | SPY | X in the regression Y = α + βX (see §4) |
| `b` | QQQ | XLE | USO | Y in the regression |
| `cash` | BIL | BIL | BIL | cash leg; always carries weight 1.0 (see §5) |

**Position convention:** `pos = +1` means long b / short a; `pos = −1`
means short b / long a.

## 3. Data inputs and point-in-time timing

- **Prices:** `data/taa_prices.csv` (via `ensure_cache`), loaded inside
  `run_daily_direct(None)` — the file's `run()` **ignores the runner's
  panel S** and self-loads the CSV. Daily closes. (DATA_SOURCES also
  lists parquet `turtle_etf_ohlc.parquet` and csv
  `pairtrade_validation_20261012.csv`; yahoo tickers BIL/GLD/QQQ/SPY/USO/XLE.)
- **Signal calendar:** daily — the EG test re-runs every trading day on
  the trailing 250-day window.

## 4. Signal computation (per trading day i ≥ 250)

1. **Engle-Granger two-step** on the trailing 250 days of (a, b):
   - Step 1: OLS `b = α + β·a` (`np.linalg.lstsq`); residuals
     `resid = b − (α + β·a)`.
   - Step 2: ADF test on residuals (`adfuller(resid, maxlag=1)`);
     **cointegrated iff p ≤ 0.05** (ECM coefficient check skipped —
     labeled simplification).
2. If NOT cointegrated → exit immediately (`in_pos = 0`); the premise
   is gone.
3. If cointegrated: z-score the current spread against the estimation
   window — `z = ((b_i − β·a_i) − mean(resid_hist)) / std(resid_hist)`;
   if `std < 1e-10` → no position.
4. **Entry:** flat → `z > +1.0`: `in_pos = −1` (short b / long a —
   b overpriced); `z < −1.0`: `in_pos = +1` (long b / short a).
5. **Exit:** in position → exit to flat at zero crossing:
   `in_pos == +1 and z ≥ 0`, or `in_pos == −1 and z ≤ 0`.
6. Position is decision-aligned at day i's close (Convention A; the
   2026-10-13 internal `pos.shift(1)` was removed — the runner's
   B.shift(1) handles execution timing).

## 5. Portfolio construction

- **Dollar-neutral:** B[b] = +0.5·pos, B[a] = −0.5·pos.
- **Cash accounting:** `B[cash] = 1.0` unconditionally. (Rationale in
  code comments: with pos=±1, long cost 0.5 = short proceeds 0.5, so the
  1.0 unit of capital sits in cash; when flat, 100% cash.)
- Weights are daily; no leverage; the two equity legs are gross 1.0
  combined when in a position.

## 6. Rebalance schedule and execution timing

- **Rebalance frequency:** daily (the EG test and z-score are recomputed
  every day; positions change only on entry/exit signals).
- **Signal → execution:** decision-aligned at the day's close; effective
  next trading day. Note the deviation: the original je-suis-tm code
  trades at the signal close; this port shifts by one day (no lookahead).

## 7. Warmup

- `min_history_months = 12` (constructor). Effective warmup: the first
  250 trading days produce no positions (loop starts at `i = window`);
  weights begin at the first day with a valid position signal
  (`B = B.loc[ok.index[ok][0]:]`).

## 8. Panel contract

- **No `prepare_panel` override; contract effectively moot:** `run(S)`
  ignores its argument and calls `run_daily_direct(None)`, which
  self-loads `data/taa_prices.csv`. The runner's trim-to-common-valid
  panel never reaches the strategy's logic. (Note: `_compute_weights`
  still requires all three mode tickers in the CSV, raising
  `RuntimeError` if any are missing.)
- Not PIT_MANAGED, not SELF_LOADING in name — but in practice fully
  self-loaded.

## 9. Reference results (for validation, not for fitting)

Docstring (Oct 12, 2026; "observed, run `python3 strategy_pairtrade.py`";
validation CSV: `data/pairtrade_validation_20261012.csv`):

- `pair_spy_qqq`: **0.89% CAGR / 0.363 Sharpe / −8.13% MaxDD**
- `pair_gld_xle`: **2.30% CAGR / 0.546 Sharpe / −6.37% MaxDD** (best of the three)
- `pair_spy_uso`: **0.40% CAGR / 0.101 Sharpe / −15.41% MaxDD**
- Lesson: ETF pair spreads are too efficient for daily z-score trading
  without leverage; the edge is real but tiny.

**⚠️ Date window not recorded in the docstring** — re-run
(`python3 strategy_pairtrade.py`, which prints `compute_stats` Start/End)
before quoting the window. Do not invent one.

## 10. Known deviations / ambiguity flags

1. **Date window missing** for the reference figures (§9) — do not
   quote a window without re-running.
2. **`run()` ignores the runner's panel** — anyone calling through
   `run(S)` gets the CSV's history regardless of the passed panel.
3. **Original traded at signal close**; this port executes next day
   (labeled deviation).
4. **ECM adjustment-coefficient check skipped** (labeled simplification):
   cointegration is ADF p ≤ 0.05 only.
5. **No borrow/shorting costs** — gross figures are upper bounds.
6. The `run_daily_direct` equity-leg rets are drawn from
   `px_close[cols]` reindexed to B's index; BIL's daily return comes from
   the CSV's BIL column (not a flat 1.0) — follow the code.

## 11. Pseudocode

```
INPUT: daily closes from data/taa_prices.csv for a, b, cash
df = closes for (a, b) with NaN rows dropped
in_pos = 0
for each day i >= 250:
    (xa, yb) = trailing 250 days of (a, b)
    (beta0, beta1) = OLS(yb ~ xa);  resid = yb - (beta0 + beta1*xa)
    pval = adfuller(resid, maxlag=1).pvalue
    if pval > 0.05:  in_pos = 0; continue            # premise gone: exit
    mu, sd = mean(resid), std(resid);  if sd < 1e-10: continue
    z = ((b_i - beta1*a_i) - mu)/sd
    if in_pos == 0:
        z > +1 -> in_pos = -1   # short b / long a
        z < -1 -> in_pos = +1   # long b / short a
    else:
        if (in_pos == +1 and z >= 0) or (in_pos == -1 and z <= 0): in_pos = 0
    pos_i = in_pos
B[b] = +0.5*pos;  B[a] = -0.5*pos;  B[cash] = 1.0
# decision-aligned daily; runner applies B.shift(1) for next-day execution
```
