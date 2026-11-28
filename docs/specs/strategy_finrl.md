# Implementation Spec — FinRL Deep RL Portfolio Allocation

**File:** `strategy_finrl.py` (class `FinRLAlgo`)
**Source:** Liu et al., "FinRL: A Deep Reinforcement Learning Library for
Automated Stock Trading in Quantitative Finance," Deep RL Workshop,
NeurIPS 2020 (arXiv:2011.09607). Environment reimplemented from the
paper's Sec. 3.2 against gymnasium + stable-baselines3 (see
`data/finrl_portfolio_env.py` for the deviation log).
**Replication status:** labeled reconstruction. Phase 1 (paper's Table 2
window) does NOT replicate the paper's TD3 figures — see §11.
**Spec scope:** the `FinRLAlgo` wrapper and its 2 registry modes. The
trained neural policies themselves live outside the repo
(`data/finrl_models/`, gitignored) and are NOT specified here — this spec
covers only how their pre-computed weight schedules are loaded and applied.

## 1. Modes

| Mode | Phase | Agent | Universe | Step frequency | Test window |
|---|---|---|---|---|---|
| `finrl_ppo_dj` | 1 | PPO | 29 DJIA constituents | daily | 2019-01-01 → 2020-09-23 |
| `finrl_ppo_etf` | 2 | PPO | 10 ETFs | weekly | 2019 → 2026 |

Registry entries carry only `{"agent", "phase"}` — there is no per-mode
`tickers` dict; the universes are the module constants below. The
`finrl_sac_dj` / `finrl_td3_dj` modes were **removed 2026-10-11**: the
off-policy 100k-step training runs exceeded 45 minutes on CPU without
finishing, weight files were never generated, and cannot be recovered
without retraining.

## 2. Universe (exact tickers)

**Phase 1 (29 DJIA constituents, fixed order):**
`AAPL, AXP, BA, CAT, CSCO, CVX, DIS, GS, HD, IBM, INTC, JNJ, JPM, KO,
MCD, MMM, MRK, MSFT, NKE, PFE, PG, RTX, TRV, UNH, V, VZ, WBA, WMT, XOM`

**Phase 2 (10 ETFs, fixed order):**
`SPY, QQQ, IWM, EFA, EEM, TLT, IEF, GLD, DBC, VNQ`

The weight schedule's columns are filtered to the close-panel columns
(`w[[c for c in w.columns if c in close.columns]]`) — unknown tickers in a
weight file cannot leak into the portfolio.

## 3. Data inputs and point-in-time timing

- **No Yahoo/FMP/FRED live inputs at run time.** `run()` ignores the
  runner's panel entirely and loads pre-computed files from `data/`:
  - Phase 1: `finrl_phase1_weights_ppo.parquet` (daily weight schedule)
    + `dow30_ohlcv.parquet` (closes; `Close` column, phase-1 tickers,
    sliced to the weight schedule's date range).
  - Phase 2: `finrl_phase2_weights_ppo.parquet` (weekly weight schedule)
    + `finrl_etf_weekly_close.parquet` (sliced likewise).
- Missing weight file → `FileNotFoundError` with the message naming the
  training script that must be run first (`data/train_finrl_phase{1,2}.py`).
- **Signal timing:** the policy's weights were chosen during training at
  date t and earn returns from t+1 — see §9.
- **Panel contract:** `PIT_MANAGED_UNIVERSE = True` (set on the class), so
  `Algo.prepare_panel` returns the runner's panel untrimmed. The panel is
  then **discarded** — `run()` never reads it (only used for the
  standalone `AlgoResult` interface). The backtest's true data source is
  the parquet cache, which is never trimmed by the runner.

## 4. Signal computation

Signals are NOT computed at run time. They are the output of the trained
PPO policy (a neural network mapping market state → continuous simplex
weights), produced offline by the training scripts. The paper's training
setup, as documented in the file's SOURCE block:

- State = balance / prices / holdings / MACD / RSI / CCI / ADX.
- Action space = continuous simplex weights (the weight-based variant of
  the paper's Table 2 experiment).
- Reward = portfolio-value change minus costs; paper's reward is
  dollar-change (v′−v); this implementation uses return-normalized
  (v′−v)/v (documented deviation).
- Turbulence gate (paper Eq. 1): halt buying / halve exposure when the
  turbulence index exceeds the 90th percentile of training turbulence
  (documented deviation of the training env; the gate's effect is baked
  into the stored weight schedules, not applied at run time).
- Train window for Table 2: 2016-01-01 → 2018-12-31 (the paper does not
  state it; documented assumption).

## 5. Portfolio construction

The stored weight schedule `w` (dates × tickers) is:

1. Reindexed to the close panel's index, forward-filled, then
   `fillna(0.0)`.
2. Guarded to known tickers (see §2).
3. NOT shifted: `B = w` — the stored weights are already decision-date
   aligned (Convention A, §9); the runner's `AlgoResult._recalculate`
   applies the single `B.shift(1)` that moves a decision at t to the
   t→t+1 holding. An extra shift here was the #211 double-lag bug
   (fixed 2026-11-19).
4. Zeroed before the first date with any nonzero weight
   (`B.loc[:first] = 0.0`), so no position is emitted before the first
   valid policy output.

`X` = close panel `pct_change().add(1.0)` with the first row set to 1.0
(daily gross-return factors).

## 6. Tie-breaking and comparison-edge summary

Not applicable — weights come from a trained policy, not a ranked rule.

## 7. Costs

- `res.fee` = **0.001 (10 bps) for Phase 1** (the paper/tutorial cost),
  **0.0002 (2 bps) for Phase 2** (repo convention) — charged on the
  `<mode>_net` twins only (fee twins, 2026-11-20). The plain modes
  declare `res.fee = 0` and are GROSS of cost. `AlgoResult` applies
  it as a proportional cost on turnover (`|ΔB| × fee`).
- Phase 1 turnover ≈ 88×/yr (daily steps); Phase 2 ≈ 12×/yr.

## 8. Warmup, validity, and start of track record

- Warmup is determined by the weight schedule's own first nonzero row —
  the track record starts at the first date the policy emitted weights,
  not at any computed warmup.
- **Panel contract (Oct 18, 2026):** `PIT_MANAGED_UNIVERSE = True` → the
  runner passes its panel untrimmed; the strategy discards it and
  self-loads the parquet weight/close caches. No runner-side trimming or
  cache freshness logic applies to the data that actually enters the
  backtest. The downside: a missing parquet file fails loudly
  (`FileNotFoundError`); a present-but-stale parquet is silently used (the
  code defines no staleness check). It never degrades to live prices.

## 9. Rebalance schedule and execution timing

- Rebalance frequency = the training step frequency: **daily** (Phase 1),
  **weekly** (Phase 2). The schedule is exactly the weight file's index.
- **Signal → execution:** weights chosen at t ARE the position held
  during t→t+1: `B = w` (decision-date aligned, Convention A). The
  runner applies the single execution shift (`AlgoResult._recalculate`:
  `B.shift(1)`), so the position decided at t earns the return from t
  to t+1. The training scripts' honest backtest
  (`test_equity_from_weights`) applies the same single shift OUTSIDE
  `AlgoResult` (`w_held = w.shift(1)`); the strategy must NOT shift
  again — the old `B = w.shift(1)` stacked a second lag (#211, fixed
  2026-11-19).

## 10. Worked example

Suppose the stored schedule has nonzero weights starting 2019-01-02 with
`w = {AAPL: 0.4, MSFT: 0.6}` decided that day. Then B on 2019-01-02 is
{AAPL: 0.4, MSFT: 0.6} (decision-date aligned, Convention A), and the
portfolio earns 0.4 × r_AAPL + 0.6 × r_MSFT on the 2019-01-02→2019-01-03
step (the runner's single `B.shift(1)` in `AlgoResult._recalculate`
moves the decision to the holding), minus 10 bps on the 2019-01-02
turnover (on the `_net` twin; the plain mode charges no cost). (Before the #211 fix, B carried an extra `w.shift(1)`, so
the 2019-01-02 decision first earned on 2019-01-03→2019-01-04 — one
day late.)

## 11. Reference results (for validation, not for fitting)

From the file's SOURCE block (re-measured Nov 19, 2026, after the #211
double-lag fix; AlgoResult path with the strategy's declared costs).
These are the NET figures — the `<mode>_net` twins; the plain modes are
gross of cost (runner trial Nov 20, 2026: Phase 1 gross 15.23% CAGR /
0.94 Sharpe / −13.10% MaxDD; Phase 2 gross 11.76% / 0.82 / −28.53%):

- **Phase 1** (`finrl_ppo_dj`, DJ29, 10 bps, 2019-01-01 → 2020-09-23):
  PPO **5.48% CAGR / 0.41 Sharpe / −13.7% MaxDD** (turnover ≈88×/yr).
  Pre-fix on the same path: 7.66%/0.53/−14.7%. (The training run's own
  recorded metrics are 1.86%/0.19/−13.7% — a different accounting path
  that charges turnover on the held weights; the strategy's AlgoResult
  figures above are the ones this file reports.)
  Baselines same window: ^DJI 8.21%/0.42/−37.1%; min-variance
  5.31%/0.34/−30.5%. **Does NOT replicate** the paper's TD3
  21.40%/1.38/−11.52% — the learned policy failed decisively on the
  paper's own window; PPO was the most stable of PPO/SAC/TD3.
- **Phase 2** (`finrl_ppo_etf`, 10 ETFs weekly, 2 bps, 2019 → 2026):
  PPO **11.41% / 0.83 / −28.7%** (turnover ≈12×/yr). Pre-fix on the
  same path: 8.59%/0.65/−29.9%. (Training run's own recorded metrics:
  11.91%/0.86/−28.7%.) Beats mom_top3
  (8.70%/0.72) and haa_simple (7.25%/0.54) on CAGR but **not**
  bench_6040 on Sharpe (10.13%/0.92/−20.8%); ties bench_ew
  (10.45%/0.85). Single seed — not seed-averaged.
- Full tables: `data/finrl_phase1_metrics.csv`,
  `data/finrl_phase2_metrics.csv`; weight schedules
  `data/finrl_phase1_weights_ppo.parquet`,
  `data/finrl_phase2_weights_ppo.parquet`.

## 12. Known deviations from the paper

1. Weight-based (simplex) action space vs the paper's share-based text
   (matches what their Table 2 experiment actually ran).
2. Return-normalized reward (v′−v)/v vs the paper's dollar-change reward.
3. Train window 2016–2018 assumed (unstated in the paper).
4. Cost 0.1% (paper/tutorial); Phase 2 uses 2 bps (repo convention).
5. State includes CCI/ADX per the original env code; the paper's text
   names only MACD/RSI.
6. SAC/TD3 modes removed — only PPO survives (training cost).

## 13. Pseudocode

```
INPUT: weight schedule parquet w (dates x tickers), close parquet C
w = w.reindex(C.index).ffill().fillna(0.0)          # align to close calendar
w = w[[c for c in w.columns if c in C.columns]]     # guard: known tickers only
B = w                                            # decision-date aligned (Convention A, #211)
first = first date with any nonzero weight
B.loc[:first] = 0.0                                 # no pre-policy position
X = C.pct_change().add(1.0); X.iloc[0] = 1.0
res = AlgoResult(X, B); res.fee = 0.001 (phase 1) or 0.0002 (phase 2) on _net modes, 0 on plain modes
portfolio return on step d = Σ_i B_i(d) × (X_i(d) − 1) − |ΔB(d)| × fee
```
