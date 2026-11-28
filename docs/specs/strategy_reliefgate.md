# Implementation Spec — Relief-Gated QQQ-DIA Rotation (RGRR)

**File:** `strategy_reliefgate.py` (class `ReliefGate`)
**Source:** Zheli Xiong (2026), "Relief-Gated Relative Rotation for
QQQ-DIA Allocation: Globally Screened Relative States, Fixed Position
Mapping, Incremental Interaction Admission, and Walk-Forward Validation",
arXiv:2607.06117v1 [q-fin.PM], 7 Jul 2026.
URL: https://arxiv.org/abs/2607.06117 (open access; implemented from the
arXiv HTML full text).
**Replication status:** VERIFIED signal stack — the paper publishes the
complete admitted signal list (Table 10: 1 main effect + 9 second-order
interactions with HAC t-stats and orientations; Table 12: 2 retained
third-order interactions), the fixed position mapping (M=0.50, τ=0.75,
η=0.05), the score construction (S = λm·S^main + λ2·S^ix2 + λ3·S^ix3,
expanding-standardized group scores, λ grid {0.25, 0.50, 0.75, 1.00}), and
the walk-forward protocol (756-trading-day training, 63-day test blocks,
re-select ONLY the lambdas per block with a turnover penalty above 300%
annualized; 10 bps one-way cost with TO_t = 2|w_t − w_{t−1}|; Sharpe on raw
daily returns). All implemented as stated.
**Spec scope:** the single `reliefgate` mode — continuous daily QQQ vs DIA
rotation with walk-forward λ re-selection on the frozen signal universe.

## 1. Modes

| Mode | Tickers | Key parameters | Description |
|---|---|---|---|
| `reliefgate` | qqq = QQQ, dia = DIA | M=0.50, τ=0.75, η=0.05; train 756d / test 63d; λ grid {0.25,0.50,0.75,1.00}; cost 10bp; turnover cap 300% | Relief-gated relative rotation: full 1+9+2 admitted signal stack, walk-forward λ re-selection, fixed tanh position mapping, η-smoothed daily QQQ weight in [0,1] (residual to DIA) |

Single mode in `RELIEFGATE_MODE_REGISTRY`.

## 2. Universe (exact tickers and roles)

- `qqq`: `QQQ` (Invesco QQQ — growth/tech leg)
- `dia`: `DIA` (SPDR Dow Jones Industrial Average — value/blue-chip leg)

The strategy is always fully invested across exactly these two tickers;
`w_DIA(t) = 1 − w_QQQ(t)` at all times. No cash leg. The signal stack
additionally requires input series for `SPY, VIX, TNX, HYG, SHY` (macro
relief states) — these are inputs only, never holdings.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for QQQ, DIA, SPY, HYG, SHY, ^VIX,
  ^TNX. `run()` IGNORES the runner's panel entirely and self-loads
  `data/reliefgate_inputs.csv` via `data/pull_reliefgate.py` (registered
  in `data/ensure_cache.py`); Yahoo is the documented download source.
- **All states are causal:** expanding z-scores (`ez`) with a
  position-based 252-observation warmup (valid from the 252nd observation;
  mean/std over available values, so nested standardizations do not
  compound warmups). B[t] decided at close t uses data through t; the
  paper's one-day execution lag is reproduced by the B recursion plus the
  runner's Convention-A shift.

## 4. Signal stack (admitted, frozen — paper Tables 10 & 12)

Let `ratio = QQQ/DIA`. Expanding z-score: `ez(x)` = (x − expanding mean) /
expanding std, NaN for the first 252 observations.

**Raw states (all causal):**
| State | Definition |
|---|---|
| `rel_mom126` | ez(ratio.pct_change(126)) — relative momentum |
| `rel_reversal` | ez(1 − ratio / ratio.cummax()) — relative drawdown/reversal |
| `rate_relief` | ez(−TNX.diff(21)) — falling long rates |
| `spy_drawdown` | ez(1 − SPY / SPY.cummax()) — broad-market drawdown |
| `high_vix` | ez(756d rolling VIX percentile) — elevated volatility |
| `vix_relief` | ez(−VIX.diff(21)) — easing volatility |
| `credit_relief` | ez(HYG.pct_change(21) − SHY.pct_change(21)) — credit appetite |

Derived: `low_vix = −high_vix`, `credit_stress = −credit_relief`.

**Admitted main effect (1):** `rate_relief` (+1) — the sole admitted main
effect.

**Admitted second-order interactions (9)** — (state_a, state_b, orientation):
1. (`vix_relief`, `credit_stress`, −1)
2. (`rel_mom126`, `credit_relief`, −1)
3. (`rate_relief`, `low_vix`, −1)
4. (`rate_relief`, `credit_relief`, −1)
5. (`rel_reversal`, `high_vix`, −1)
6. (`rate_relief`, `spy_drawdown`, +1)
7. (`rel_reversal`, `rate_relief`, +1)
8. (`credit_relief`, `credit_stress`, −1)
9. (`rel_reversal`, `credit_relief`, +1)

**Admitted third-order interactions (2)** — (a, b, c, orientation):
1. (`rel_mom126`, `rel_reversal`, `rate_relief`, +1)
2. (`rel_reversal`, `rate_relief`, `spy_drawdown`, +1)

**Group scores** (paper: mean over the admitted set; expanding-standardized):
- `S^main` = ez(mean of oriented main states)
- `S^ix2` = ez(mean of the 9 oriented products `o·ez(a·b)`)
- `S^ix3` = ez(mean of the 2 oriented products `o·ez(a·b·c)`)
- Each group mean uses `skipna=False`: a group score is valid only when
  EVERY admitted signal in the group is valid.

**Composite score:** `S = λm·S^main + λ2·S^ix2 + λ3·S^ix3`,
`Z(S) = ez(S)` (expanding z-score of the composite).

## 5. Position mapping and smoothing (fixed strategy attributes)

- Raw target QQQ weight: `w~_QQQ = 0.5 + M·tanh(Z(S)/τ)`, M = 0.50,
  τ = 0.75 → continuous weight in [0, 1].
- Paper eq. 19 one-day lag reproduced exactly as a recursion:
  `B[t] = 0.95·B[t−1] + 0.05·w~_t` (implemented via `scipy.signal.lfilter`
  with `b=[η], a=[1, −(1−η)]`, η = 0.05; filter state initialized at
  0.5 for training backtests and at the last weight when extending a
  test block).
- `w_DIA = 1 − w_QQQ`. B[t] is the weight decided at close t
  (Convention A — the runner applies the one-day execution lag).

## 6. Walk-forward protocol (λ re-selection only)

- All 64 λ combos ({0.25, 0.50, 0.75, 1.00}³) are pre-scored: for each
  combo the expanding-Z composite and raw target path are computed over
  the full history (causal: expanding through t).
- The first test block starts after: first valid group-score date + 252d
  (expanding-score warmup of valid observations) + 756d training.
- Blocks of 63 trading days: on each block, select the λ combo maximizing
  `train_Sharpe − 1.0·max(0, train_turnover − 3.0)` on the trailing
  756-day window, where the training backtest is net of the 10bp cost
  (turnover = 2·|ΔB| per day, annualized) and the position path starts
  neutral (filter init 0.5).
- The chosen combo's raw-target path is then smoothed over the test
  block (with 126d of lead-in for the filter transient), extending the
  continuous B path. If a block's target path is non-finite (should not
  happen), hold the last weight rather than emitting NaN.
- **Frozen inside the OOS loop:** the signal vocabulary (1+9+2),
  orientations, M/τ/η, and the tanh mapping. Only the three λs move.

## 7. Cost and turnover conventions

- 10 bps one-way on `TO_t = 2|w_t − w_{t−1}|` (the factor of two = selling
  one sleeve to buy the other); Sharpe on raw (not excess) daily returns.
- The library runner backtests GROSS of the 10bp cost (repo convention);
  `main()`'s validation CSV reports both gross and net (computed with the
  paper's TO convention for direct comparison).

## 8. Tie-breaking and edge-case rules

| Decision | Rule |
|---|---|
| λ selection tie | Strict `>` required to displace the incumbent (first combo wins ties) |
| Singular covariance in turbulence-like steps | n/a (no covariance inversions in the signal path) |
| Non-finite target path in a test block | Hold last weight; never emit NaN |
| Training Sharpe undefined (zero/NaN std) | Combo skipped |
| No valid group scores at all | `RuntimeError` (fail loudly) |

## 9. Warmup, validity, and start of track record

- `min_history_months = 48`. Decomposition: HYG starts 2007-04-11; +
  252d expanding-z warmup; + 252d of valid group scores (score-standardization
  warmup); + 756d training → first valid walk-forward OOS block ~2011
  (paper: 2008 start on data from 2006-06-22).
- The returned B is dropped of all-NaN rows; `run_daily_direct` raises if
  empty.
- **Panel contract:** effectively moot — the strategy does NOT override
  `Algo.prepare_panel` and `run(S)` ignores the runner's panel entirely,
  self-loading `data/reliefgate_inputs.csv`. There is no interaction
  between the runner's trim and the strategy's warmup.

## 10. Rebalance schedule and execution timing

- **Frequency:** daily (the paper is intrinsically daily: 21/63/126-day
  horizons, 756d training, 63d test blocks).
- **Signal → execution:** B[t] decided at close t; η-smoothing gives the
  path its one-day-lag dynamics (eq. 19); the runner's `B.shift(1)`
  applies the Convention-A execution lag.
- **Between λ re-selections:** the B path is continuous — the test-block
  λ choice changes only the target being smoothed toward.

## 11. Worked example

On day t the group scores are S^main = +0.8, S^ix2 = −0.3, S^ix3 = +0.5
(already expanding-standardized). The walk-forward-selected lambdas for
the current block are (0.50, 0.25, 0.75): S = 0.5(0.8) + 0.25(−0.3) +
0.75(0.5) = 0.70; suppose Z(S) = +0.9 → w~ = 0.5 + 0.5·tanh(0.9/0.75) ≈
0.5 + 0.5(0.834) ≈ 0.917 → B[t] = 0.95·B[t−1] + 0.05·0.917. If B[t−1] was
0.60, B[t] ≈ 0.616: the rule leans toward QQQ but moves only 5% of the
way toward the raw target each day.

## 12. Reference results (for validation, not for fitting)

Paper's headline window (net of 10bp costs): **18.33% CAGR / 0.94 Sharpe /
−29.41% MaxDD** (2018 OOS window).

Ours (walk-forward 2011-05-16 → 2026-10-13; `main()` validation):
- Full walk-forward: CAGR 15.62% vs 19.00% for 100% QQQ; MaxDD −30.59%
  net (−35.12% for 100% QQQ, −32.23% for 50/50).
- From 2018-06-28 (paper headline window), net of 10bp: **16.68% CAGR /
  0.84 Sharpe / −30.6% MaxDD** vs 100% QQQ 19.93% / 0.83 / −35.1% and
  50/50 16.11% / 0.80 / −32.2%. Annualized turnover 331% (paper:
  354–506%), avg QQQ weight 46% (paper ~49%).
- Per-mode CSV: `data/reliefgate_validation_20261013.csv` (written by
  `main()`; gitignored, regenerable). GROSS-of-cost figures are also in
  the CSV (runner convention).

## 13. Known deviations / labeled assumptions (from the docstring)

(a) VIX-percentile lookback is unstated in the paper
    ("expanding-standardized VIX percentile"); we use a 756-day rolling
    percentile, the same choice as the author's companion cash-overlay
    paper (arXiv:2606.09025v2), whose code pattern this file follows.
(b) The turnover-penalty coefficient is unspecified; we use
    score = train_Sharpe − 1.0·max(0, train_turnover − 3.0), evaluated
    net of the 10bp cost on the training window.
(c) Data: yfinance adjusted closes (QQQ/DIA/SPY/HYG/SHY, ^VIX, ^TNX)
    instead of the paper's local Moomoo data. HYG starts 2007-04-11
    here → first OOS block ~2011 (paper: 2008 on data from 2006-06-22).
(d) Expanding z-scores use a position-based 252-observation warmup,
    reproducing the paper's timeline (nested standardizations do not
    compound warmups); the first training window additionally starts
    252 trading days after the first valid group score.
(e) The runner backtests GROSS of the paper's 10bp cost; the validation
    CSV also reports NET-of-cost figures.
(f) Daily strategy; `run()` delegates to `run_daily_direct()`; B is
    Convention-A.

## 14. Pseudocode

```
INPUT: daily panel P = {QQQ, DIA, SPY, VIX, TNX, HYG, SHY}  (self-loaded)
ratio = QQQ / DIA
ez(x) = expanding z-score, NaN for first 252 observations
STATES (causal):
    rel_mom126 = ez(ratio.pct_change(126))
    rel_reversal = ez(1 - ratio/ratio.cummax())
    rate_relief = ez(-TNX.diff(21))
    spy_drawdown = ez(1 - SPY/SPY.cummax())
    high_vix = ez(rolling-756d VIX percentile)
    vix_relief = ez(-VIX.diff(21))
    credit_relief = ez(HYG.pct_change(21) - SHY.pct_change(21))
    low_vix = -high_vix;  credit_stress = -credit_relief
GROUP SCORES (mean over admitted oriented set, skipna=False; then ez):
    S^main = ez(mean([+1*rate_relief]))
    S^ix2  = ez(mean([o*ez(a*b) for the 9 admitted pairs]))
    S^ix3  = ez(mean([o*ez(a*b*c) for the 2 admitted triples]))
for each of 64 lambda combos (λm,λ2,λ3) in {0.25,0.5,0.75,1.0}^3:
    S = λm*S^main + λ2*S^ix2 + λ3*S^ix3;  Z = ez(S)
    w~(combo) = 0.5 + 0.5*tanh(Z/0.75)          # causal full-history path
t0 = first valid Z date + 252d + 756d
B = NaN series; last_b = 0.5
for each 63d test block [bstart, bend) from t0:
    train = [bstart-756, bstart)
    best = argmax over combos of
           (Sharpe of smoothed training path net of 10bp on TO=2|ΔB|)
           - 1.0*max(0, annualized_train_turnover - 3.0)
    smooth best-combo w~ over [bstart-126, bend) with B[t]=0.95B[t-1]+0.05w~_t
         (filter state seeded at last_b); write block into B; last_b = B[bend-1]
B_QQQ = B.dropna();  B_DIA = 1 - B_QQQ     # decided at close t; runner shifts for execution
```

## 15. Notes / ambiguities

1. **Self-loading strategy:** `run(S)` ignores S — any runner-side panel
   or contract change has no effect on this strategy. Keep
   `data/reliefgate_inputs.csv` (via `data/pull_reliefgate.py`) fresh.
2. **Assumption (a)/(b)** are the two judgment calls a reimplementation
   must reproduce exactly: 756d VIX percentile; turnover penalty
   coefficient 1.0 above 300% annualized.
3. The training-backtest filter is initialized at 0.5 (neutral) while
   test-block extension is initialized at the last realized weight —
   reproduce both initializations.
