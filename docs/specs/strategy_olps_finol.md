# Implementation Spec — FinOL-benchmark OLPS: PPT / SSPO / SP / WAAS / CW-OGD

**File:** `strategy_olps_finol.py` (class `OLPSFinOL`)
**Source:**
- PPT: Zhao-Rong Lai, Dao-Qing Dai, Chuan-Xian Ren, Ke-Kun Huang, "A
  Peak Price Tracking-Based Learning System for Portfolio Selection,"
  IEEE TNNLS 2017/2018. Author reference:
  https://github.com/laizhr/ppt (PPT.m / PPT_run.m). Status:
  RECONSTRUCTION FROM AUTHOR REFERENCE CODE — ported line-by-line
  (prediction, centering, epsilon update, simplex projection); timing
  adapted to next-OPEN.
- SSPO: Zhao-Rong Lai et al., "Short-term Sparse Portfolio Optimization
  based on Alternating Direction Method of Multipliers," JMLR vol. 19,
  no. 63, 2018. Author reference: https://github.com/laizhr/sspo.
  Status: RECONSTRUCTION FROM AUTHOR REFERENCE CODE — ADMM loop ported
  directly (soft-thresholding, Sherman–Morrison solve, zeta-scaled
  simplex projection); max_iter capped at 1000 (reference: 1e4) for
  speed; convergence on the sum-to-one primal residual exactly as in
  the reference.
- SP: Y. Singer, "Switching Portfolios," Int. J. Neural Systems, 1997
  (via Li & Hoi's OLPS survey arXiv:1212.2129, Singer 1997 Eq. (6)):
  `b_{t+1} = (1−g−g/(m−1))·w_t + g/(m−1)` with `w_t` the drifted
  (post-return) portfolio. The survey's typeset formula omits the drift
  term; the drifted form is the standard "fixed-share to a different
  expert" implementation. Status: LABELED RECONSTRUCTION —
  gamma = 0.01 / 0.001 are our choices.
- WAAS: Yong Zhang & Xingyu Yang, "Online Portfolio Selection Strategy
  Based on Combining Experts' Advice," Computational Economics 50(1),
  2017. Status: LABELED RECONSTRUCTION — the paper's exact WAA learning
  schedule is not reproduced from accessible sources; we implement the
  standard Hedge form (`w ← w·x^η`, renormalized) the analysis reduces
  to for single-stock experts.
- CW-OGD: Y. Zhang et al., "Combining expert weights for online
  portfolio selection based on the gradient descent algorithm,"
  Knowledge-Based Systems 234, 107533, 2021. Online gradient descent on
  the simplex over single-stock experts with log-loss:
  `w ← proj(w − lr·∇(−log(w'x)))`. Status: LABELED RECONSTRUCTION —
  step-size schedule is our choice.
- GRW (Levina & Shafer 2008) was NOT built: no accessible source gives
  the exact update rule — skipped rather than guessed.
**Spec scope:** the 10 modes in `MODE_PARAMS` / `MODE_REGISTRY`.

## 1. Modes

| Mode | Algo | w | eps | gamma | eta | lr |
|---|---|---|---|---|---|---|
| `ppt_w5` | ppt | 5 | 100.0 | — | — | — |
| `ppt_w10` | ppt | 10 | 100.0 | — | — | — |
| `sspo` | sspo | 5 | — | — | — | — |
| `sspo_w10` | sspo | 10 | — | — | — | — |
| `sp` | sp | — | — | 0.01 | — | — |
| `sp_lowg` | sp | — | — | 0.001 | — | — |
| `waas` | waas | — | — | — | 1.0 | — |
| `waas_e05` | waas | — | — | — | 0.5 | — |
| `cwogd` | cwogd | — | — | — | — | 0.5 |
| `cwogd_l01` | cwogd | — | — | — | — | 0.1 |

Each registry entry: `{"algo": "OLPSFinOL", "tickers": {"universe":
"sp500"}, "params": {"mode": key}, "description": label}`. Note the
`MODE_PARAMS` dict keys also carry a human `label` and the constructor
accepts `mode` names from `MODE_PARAMS`.

## 2. Universe (exact tickers and roles)

The per-algorithm "universe" role = the PIT index (default `sp500`;
allowed `sp500 | nasdaq100 | dow30`). The traded pool is **PIT S&P 500
members at the test start** (via `data.investable_universe.members_on`),
intersected with tickers having **complete open AND close history** in
`data/<index>_ohlcv.parquet`. SPY in `DATA_SOURCES` is a runner-panel
placeholder only.

**Survivorship implication (labeled Nov 17, 2026, verdict burn-down
batch E1):** the complete-history intersection conditions the pool on
survival to the panel end — a member that delisted, was acquired, or
stopped trading mid-panel is excluded from the start. Reported
returns are therefore UPPER BOUNDS relative to a survivorship-free
universe; the size of the bias is unquantified.

## 3. Data inputs and point-in-time timing

- **OHLCV panel:** `data/<index>_ohlcv.parquet` (Open, Close),
  self-loaded by `_load_ohlcv()`; missing file raises a loud
  `RuntimeError` naming the `data/pull_ohlcv.py` rebuild command.
- **Execution — next-OPEN (Maulin's rule):** signal at close t → hold
  old portfolio overnight t→t+1 → trade to new weights at open t+1
  paying `gamma` (2 bps) on turnover from the drifted portfolio →
  hold new weights intraday t+1. P&L = overnight × intraday.

## 4. Signal computation (per algorithm)

**PPT** (`_PPTState`, w = 5/10, eps = 100.0): peak-price prediction
`x_pred = max(closes over window) / close_t` (before w observations
accumulate, falls back to `x_t`). Centered update with epsilon = 100:
`b ← b + eps·(x_pred − mean(x_pred))/‖x_pred − mean‖`, then simplex
projection. Pure mean-reversion bet — "buy what's furthest below its
recent peak."

**SSPO** (`_SSPOState`, w = 5/10): same peak-tracking prediction, but
with `w+1` closes required (prediction uses
`H[−w:].max / H[−1]`); prediction transform `x_pred = 1.1·log(max(x,1e-12)) + 1`.
Portfolio from a sparse ADMM optimization:
- Parameters: `lam = 0.5, gamma = 0.01, eta = 0.005, zeta = 500.0,
  max_iter = 1000`, `tao = lam/gamma`.
- ADMM loop: soft-thresholding (`gamma`), Sherman–Morrison solve of
  `(aI + c·11')⁻¹`, primal residual = `b.sum() − 1`, convergence at
  `|residual| < 1e-4`.
- Output: `simplex_proj(zeta · b)` — zeta-scaled projection
  concentrates wealth on a few names.

**SP** (`_SPState`, gamma = 0.01 / 0.001): Singer's switching
portfolios. Drift the portfolio by the day's return (`w = b·x/(b·x)`),
then fixed-share toward the *other* experts:
`b ← (1 − g − g/(m−1))·w + g/(m−1)`, clipped to [0,1], renormalized.

**WAAS** (`_WAASState`, eta = 1.0 / 0.5): Hedge / exponential-weights
over single-stock experts: `w ← w·x^η`, renormalized (x floored at
1e-12).

**CW-OGD** (`_CWOGDState`, lr = 0.5 / 0.1): OGD on the expert simplex
with log-loss: `grad = −x/(b·x)`; `b ← simplex_proj(b − lr·grad)`.

## 5. Per-mode parameter table

See §1. Global: `GAMMA = 0.0002` (2 bps), `WARMUP = 60` trading days
(uniform hold). SSPO internals: `lam = 0.5, gamma = 0.01, eta = 0.005,
zeta = 500.0, max_iter = 1000`.

## 6. Rebalance schedule and execution timing

- **Rebalance frequency:** daily. States learn from the day's
  close-to-close relative `x_t` (PPT/SSPO also from the closes
  themselves) and output `b_{t+1}`.
- **Signal → execution:** next-OPEN. The main loop uses the state's
  `.b` as `b_next` (chosen from data through close t), trades at open
  t+1 from the overnight-drifted portfolio paying 2 bps on turnover,
  then observes day t+1 for tomorrow's decision. `res.execution =
  "open"`, `res.daily_turnover`, `res.equity_net` attached. The
  engine's own P&L is authoritative.
- **Execution accounting — fill-aware X (#100 Pattern-A, Nov 2026):**
  the returned `X_d` is NOT plain close-to-close relatives. The
  honest daily return `R[d]` (overnight on the old portfolio ×
  intraday on the new, net of 2 bps) is encoded uniformly across
  columns as `X_d[d] = 1 + R[d] / Σ B.shift(1)[d]`, so the runner's
  `(B.shift(1)*(X-1))` reproduces `equity_net` to machine precision
  (verified: max abs daily-return difference ~1e-16, zero cash-
  mismatch days). The internal `X` used by the OLPS state machine is
  untouched.

## 7. Warmup and start of track record

60 uniform-hold trading days before trading (states observe during
warmup). The universe is fixed at the panel start (PIT members then) —
names are NOT re-selected through the run.

## 8. Panel contract

`PIT_MANAGED_UNIVERSE = True` — the strategy self-loads its own OHLCV
panel from `data/<index>_ohlcv.parquet`; `run()` ignores its `S`
argument and loads the parquet directly (no `prepare_panel` override;
contract moot). Gate-4 ticker discovery treats it as exempt.

## 9. Reference results (for validation, not for fitting)

Our own measured numbers: **not recorded in the docstring — re-run
before quoting.** Per-mode validation lives in
`research/olps_finol_validate_20261014.csv` (2015→2026, PIT S&P 500,
2 bps, open execution). The docstring notes PPT/SSPO drawdowns cluster
in sustained drawdowns of the laggards they load up on (e.g. 2020
crash, 2022 bear); meta-learner drawdowns come from chasing winners
into reversals. Since the #100 fill-aware-X fix (Nov 2026) the
runner's figures equal these honest figures exactly; pre-fix runner
rows (Nov 11, 2026) overstated PPT/SSPO/CW-OGD badly (e.g. ppt_w10
+21.52% CAGR vs honest −4.16%; sspo_w10 +17.25% vs honest +0.52%;
cwogd Sharpe 0.50 vs honest 0.19).

## 10. Known deviations from the source

1. Next-OPEN execution; all papers assume close-to-close.
2. Universe: PIT S&P 500 ∩ complete OHLC history — NOT the papers'
   NYSE(O)/TSE benchmark datasets.
3. SSPO ADMM max_iter capped at 1000 (reference: 1e4); convergence
   criterion identical (sum-to-one primal residual).
4. SP gamma (0.01 / 0.001) is our choice; the paper's experimental
   gamma is not stated in accessible sources.
5. WAAS implements the standard Hedge reduction, not the paper's exact
   WAA schedule.
6. CW-OGD step-size schedule is our choice.
7. Warmup 60 trading days (papers: none specified).

## 11. Honest ambiguity flags

- The PPT peak-prediction fallback (`x_pred = x_t` before w closes
  accumulate) and the SSPO `w+1`-close requirement vs PPT's `w`-close
  requirement are ported from the author reference code — follow the
  code exactly; the asymmetry is in the reference, not a bug we
  introduced.
- The `fred` entry in DATA_SOURCES was `["OLPSKTPTSCRP"]` for the
  sibling file — a bogus entry (not a real FRED series), removed
  Nov 2026 (#100). It is `[]` here, as it should be; the strategy
  self-loads everything.
- `run()`'s signature accepts `S`/`opens` but ignores both (always
  loads the parquet). Do not pass a panel expecting it to be used.

## 12. Pseudocode

```
INPUT: Open/Close panels for PIT index members (complete history)
X[:,d] = close_{d+1}/close_d
state = make_state(mode); b_hat = uniform
warmup: 60 days, states observe (PPT/SSPO also fed closes), hold uniform
for t in 60 .. n_days-2:
    b_next = state.b.copy()                      # decided from data through close t
    o_rel = open_{t+1}/close_t;  b_open = drift(b_hat, o_rel)
    turnover[t+1] = |b_next - b_open|.sum()/2
    c_rel = close_{t+1}/open_{t+1}
    on_ret = b_hat . o_rel;  id_ret = b_next . c_rel
    b_hat = drift(b_next, c_rel)
    state.step(X[:, t] [, closes_{t+1}])          # observe for tomorrow
    B_d[t] = b_next
rets_net = (1 + on_ret*id_ret - 1) * (1 - gamma*turnover) - 1
equity_net = cumprod(1 + rets_net)

PPT step:   x_pred = max(H)/H[-1] (window w); b = proj(b + 100*(x_pred-mean)/norm)
SSPO step:  x_pred = 1.1*log(max(H[-w:])/H[-1]) + 1; b = proj(500 * ADMM(x_pred))
SP step:    w = drift(b, x); b = (1-g-g/(m-1))*w + g/(m-1); clip; renorm
WAAS step:  b = b * x^eta; renorm
CW-OGD step:b = proj(b - lr * (-x/(b.x)))
```

## Quarantined modes (Oct 31, 2026)

ppt_w5 moved to `research/sandbox/sandbox_strategy_olps_finol.py` — see `research/sandbox/QUARANTINE.md` for per-mode reasons and Oct 30 run numbers. The mode tables above describe the modes as built; they no longer run in the root library.
