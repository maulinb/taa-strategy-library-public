# Implementation Spec — KTPT and SCRP (FinOL OLPS: pattern-matching / successive CRP)

**File:** `strategy_olps_ktpt_scrp.py` (class `OLPSKTPTSCRP`)
**Source:**
- KTPT: Zhao-Rong Lai et al., kernel-based trend pattern tracking
  system for portfolio optimization. Per FinOL (shenrun/finol, fork of
  jiahaoli57/finol): "KTPT | Classic OLPS: Pattern-matching | Lai et
  al. 2018 | Data Mining and Knowledge Discovery." Three-state price
  prediction (following / reverting / neutral patterns from asset
  price trends) + kernel-based tracking that measures similarity
  between the current portfolio and predicted price relatives to
  control each asset's influence. Status: LABELED RECONSTRUCTION —
  implemented from the FinOL baseline description and the paper
  abstract's characterization. No verified replication claimed.
- SCRP: Gaivoronski & Stella (2000), "Stochastic Nonstationary
  Optimization for Finding Universal Portfolios." Successive CRP: at
  each time t, directly adopt the Best Constant Rebalanced Portfolio
  computed on data up to t as the portfolio for t+1. Status: LABELED
  RECONSTRUCTION — the BCRP sub-solve uses our standard log-optimal
  solver; the paper's stochastic-optimization details are not
  reproduced.
**Spec scope:** the four modes in `MODE_PARAMS` / `MODE_REGISTRY`.

## 1. Modes

| Mode | Algo | w | Meaning |
|---|---|---|---|
| `ktpt_w5` | ktpt | 5 | KTPT, trend window w = 5 |
| `ktpt_w10` | ktpt | 10 | KTPT, trend window w = 10 |
| `scrp` | scrp | 20 | SCRP, BCRP recomputed every 20 days |
| `scrp_60` | scrp | 60 | SCRP, BCRP recomputed every 60 days |

Each registry entry: `{"algo": "OLPSKTPTSCRP", "tickers": {"universe":
"sp500"}, "params": {"mode": key}, "description": label}`. For SCRP the
`w` parameter is the BCRP **refresh interval**, not a price window.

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

**KTPT** (`_KTPTState`, w = 5/10, kernel bandwidth h = 0.5):

1. Three-state trend prediction from the (n, w) window of relatives:
   per-asset z-score `z = (mean(window) − 1)/std(window)`.
   - `z > +0.5` (uptrend) → follow: `pred = mean(window)`.
   - `z < −0.5` (downtrend) → revert: `pred = 1/max(mean, 1e-6)`.
   - otherwise → neutral: `pred = 1`.
   Predictions clipped to [0.5, 2.0].
2. Kernel-based trust: Gaussian kernel
   `exp(−0.5·(‖cur − p‖/h)²)` between the current window and the
   last 500 stored windows; `trust = clip(mean(similarities), 0.05,
   0.95)`; with < 10 stored windows, `trust = 0.5`.
3. Portfolio = `simplex_proj(trust·(pred/Σpred) + (1−trust)·uniform)`.

**SCRP** (`_SCRPState`, refresh = 20/60): successive constant
rebalanced portfolio — hold the BCRP on the expanding window of
relatives. Recomputed every `refresh` days (only when > 30 relatives
have accumulated); between recomputes the portfolio is held unchanged.
The BCRP sub-solve is `_log_optimal`: L-BFGS-B on the softmax
(log-space) parameterization maximizing mean log wealth, with
maxiter = 200, ftol = 1e-9; falls back to uniform 1/n on optimizer
failure (prints a notice). **D11 vertex guard (Nov 2026, audit finding
D11):** after the warm solve, the result is compared against the best
of {warm start, uniform, every single-asset vertex}; if a candidate
beats it, the solver re-solves from the softened best candidate and
from uniform (L-BFGS-B `gtol=1e-12`, maxiter=300) and returns the best
portfolio by objective — so the returned portfolio is never worse than
the best single stock on the sample. On days the warm solve is already
best, the result is bit-identical to the pre-fix solve. KTPT never
calls `_log_optimal`, so only the two SCRP modes are affected.

**KTPT window timing subtlety (follow the code):** in the main loop,
the KTPT window is `X[:, t−w : t]` — the w days ending at t−1, i.e.
the portfolio for t+1 is chosen with information available at close t
(the window EXCLUDES day t). During warmup, windows are zero-padded
with ones to reach length w (`pad = ones((w − len, n))` prepended).

## 5. Per-mode parameter table

| Parameter | `ktpt_w5` | `ktpt_w10` | `scrp` | `scrp_60` |
|---|---|---|---|---|
| w | 5 (trend window) | 10 (trend window) | 20 (refresh days) | 60 (refresh days) |
| h (kernel bandwidth) | 0.5 | 0.5 | — | — |
| Trend z thresholds | ±0.5 | ±0.5 | — | — |
| Trust clip | [0.05, 0.95] | [0.05, 0.95] | — | — |
| Window history cap | 500 | 500 | expanding (unbounded) | expanding |
| BCRP min observations | — | — | > 30 | > 30 |
| Transaction cost | 2 bps | 2 bps | 2 bps | 2 bps |

## 6. Rebalance schedule and execution timing

- **Rebalance frequency:** daily. KTPT outputs a new portfolio every
  day; SCRP holds the BCRP between refresh days.
- **Signal → execution:** next-OPEN. The main loop uses the state's
  portfolio as `b_next` (for KTPT: computed from the window ending at
  close t; for SCRP: the last computed BCRP), trades at open t+1 from
  the overnight-drifted portfolio paying 2 bps on turnover.
  `res.execution = "open"`, `res.daily_turnover`, `res.equity_net`
  attached. The engine's own P&L is authoritative.
- **Execution accounting — fill-aware X (#100 Pattern-A, Nov 2026):**
  the returned `X_d` is NOT plain close-to-close relatives. The
  honest daily return `R[d]` (overnight on the old portfolio ×
  intraday on the new, net of 2 bps) is encoded uniformly across
  columns as `X_d[d] = 1 + R[d] / Σ B.shift(1)[d]`, so the runner's
  `(B.shift(1)*(X-1))` reproduces `equity_net` to machine precision
  (verified: max abs daily-return difference ~1e-16, zero cash-
  mismatch days). The internal `X` used by the KTPT/SCRP state
  machine is untouched.

## 7. Warmup and start of track record

`WARMUP = 60` uniform-hold trading days before trading (states observe
during warmup; KTPT's windows are one-padded to full length during the
early warmup). The universe is fixed at the panel start (PIT members
then) — names are NOT re-selected through the run. **SCRP warmup fix
(#100, Nov 2026):** the main loop's first step re-fed the relative
already consumed by the warmup loop's last step, double-counting one
day in the expanding BCRP window; the first main-loop step now reuses
the warmup state instead, shifting later BCRP refresh days by one
(scrp honest CAGR 20.998% → 20.757%; scrp_60 6.450% → 6.172%).

## 8. Panel contract

`PIT_MANAGED_UNIVERSE = True` — the strategy self-loads its own OHLCV
panel from `data/<index>_ohlcv.parquet`; `run()` ignores its `S`
argument and loads the parquet directly (no `prepare_panel` override;
contract moot). Gate-4 ticker discovery treats it as exempt.

## 9. Reference results (for validation, not for fitting)

Our own measured numbers: **not recorded in the docstring — re-run
before quoting.** Per-mode validation lives in
`research/olps_ktpt_scrp_20261012.csv` (2015→2026, PIT S&P 500, 2 bps,
open execution). The docstring notes KTPT drawdowns come from
trend-state misclassification clusters; SCRP drawdowns mirror the
BCRP's own drawdown. Since the #100 fill-aware-X fix (Nov 2026) the
runner's figures equal the honest figures exactly; pre-fix runner rows
(Nov 11, 2026) were close but not exact (e.g. ktpt_w5 10.40% vs
honest 10.51%).

## 10. Known deviations from the source

1. Next-OPEN execution; all papers assume close-to-close.
2. Universe: PIT S&P 500 ∩ complete OHLC history — NOT the papers'
   NYSE(O)/TSE benchmark datasets.
3. KTPT: the paper's exact three-state classifier and kernel tracking
   update are not publicly specified in accessible sources; the
   described spirit is implemented (±0.5 z thresholds, h = 0.5, trust
   clipping) — documented.
4. SCRP: BCRP recomputed every `refresh` days on the expanding window
   to bound cost; the paper recomputes every period. The BCRP
   sub-solve is our standard log-optimal solver, not the paper's
   stochastic optimization.
5. Warmup 60 trading days (papers: none specified).

## 11. Honest ambiguity flags

- **KTPT's window excludes day t** (`X[:, t−w:t]`) while the decision
  is made "at close t" — the most recent observation used is day t−1's
  relative. This is conservative (no lookahead) but means KTPT reacts
  one day slower than a same-close implementation. Follow the code.
- The constructor falls back to `MODE_PARAMS["ktpt_w5"]` for unknown
  mode strings (silent default — unlike the other OLPS files, which
  raise). Flagged for awareness; do not change without his direction.
- `run()` ignores both `S` and `opens` — always self-loads. Same note
  as the sibling files.

## 12. Pseudocode

```
INPUT: Open/Close panels for PIT index members (complete history)
X[:,d] = close_{d+1}/close_d
state = _KTPTState(n, w) or _SCRPState(n, refresh=w); b_hat = uniform
warmup: 60 days, hold uniform; states observe (KTPT: one-padded windows)
for t in 60 .. n_days-2:
    if ktpt: win = X[:, t-w:t].T;        b_next = state.step(win.T)
    elif t == 60:                        b_next = state.b.copy()  # #100: warmup already fed X[:, 59]
    else:                                b_next = state.step(X[:, t-1])
    o_rel = open_{t+1}/close_t;  b_open = drift(b_hat, o_rel)
    turnover[t+1] = |b_next - b_open|.sum()/2
    c_rel = close_{t+1}/open_{t+1}
    b_hat = drift(b_next, c_rel)
    B_d[t] = b_next
rets_net = (1 + (b_hat_old.o_rel)*(b_next.c_rel) - 1) * (1 - gamma*turnover) - 1
equity_net = cumprod(1 + rets_net)

KTPT step(rel_window (n,w)):
    z = (mean-1)/std per asset
    pred = mean where z>0.5; 1/mean where z<-0.5; 1 else; clip [0.5,2]
    sims = Gaussian(h=0.5) vs last 500 windows; trust = clip(mean, .05, .95) (0.5 if <10)
    b = proj(trust*pred/sum(pred) + (1-trust)/n)
SCRP step(x):
    append x; if t % refresh == 0 and len > 30: b = log_optimal(all rels)
```
