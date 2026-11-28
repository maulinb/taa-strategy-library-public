# Implementation Spec — Extended Online Portfolio Selection: CORN / RMR / WMAMR / UP / EG / TPPT

**File:** `strategy_olps_extended.py` (class `OLPSExtended`)
**Source:**
- CORN: Bin Li, Steven C. H. Hoi, Vivekanand Gopalkrishnan, "CORN:
  Correlation-driven Nonparametric Learning Approach for Portfolio
  Selection," ACM TIST 2(3), 2011. Local PDF:
  `docs/literature/priority/corn.pdf`. Status: RECONSTRUCTION FROM PAPER
  TEXT + SURVEY FORMULA.
- RMR: Dingjiang Huang et al., "Robust Median Reversion Strategy for
  On-Line Portfolio Selection," 2013. Status: RECONSTRUCTION FROM PAPER
  TEXT + MLFINLAB DOCS. Paper params: w = 5, eps = 5.
- WMAMR: Tieming Gao, Yueting Zhang, "Weighted Moving Average Mean
  Reversion," 2013. Status: RECONSTRUCTION FROM SECONDARY DESCRIPTIONS
  (eps = 10, w = 5 are OLMAR's settings; WMAMR's exact eps not
  confirmed).
- UP: Thomas M. Cover, "Universal Portfolios," Mathematical Finance
  1(1), 1991. Status: FAITHFUL TO THE PUBLISHED FORMULA, FINITE-EXPERT
  APPROXIMATION.
- EG: Helmbold, Schapire, Singer & Warmuth, "On-Line Portfolio Selection
  Using Multiplicative Updates," Mathematical Finance 8(4), 1998.
  Status: FAITHFUL TO THE PUBLISHED UPDATE (paper's experimental
  eta = 0.05; the paper's uniform-mixing variant is NOT applied —
  documented, not silently added).
- TPPT: H. L. Dai et al., KBS 239 (2022), 107957. Status:
  RECONSTRUCTION FROM THE PAPER'S DESCRIPTION (full paper text not
  accessible; three-state + ensemble structure follows the
  abstract/title description).
**Spec scope:** the 12 modes in `MODE_PARAMS` / `EXTENDED_MODE_REGISTRY`
(`MODE_REGISTRY` is a back-compat alias).

## 1. Modes

| Mode | Algo | w | rho | eps | eta | extra |
|---|---|---|---|---|---|---|
| `corn` | corn | 5 | 0.10 | — | — | — |
| `corn_w10` | corn | 10 | 0.10 | — | — | — |
| `rmr` | rmr | 5 | — | 5.0 | — | — |
| `rmr_w10` | rmr | 10 | — | 5.0 | — | — |
| `wmamr` | wmamr | 5 | — | 10.0 | — | — |
| `wmamr_w10` | wmamr | 10 | — | 10.0 | — | — |
| `up` | up | — | — | — | — | n_rand = 100 Dirichlet(1) experts |
| `up_norand` | up | — | — | — | — | n_rand = 0 |
| `eg` | eg | — | — | — | 0.05 | — |
| `eg_agg` | eg | — | — | — | 0.5 | — |
| `tppt` | tppt | 5 | — | 1.0 | — | ensemble = False |
| `tppt_ens` | tppt | 5 | — | 1.0 | — | ensemble = True (w ∈ {5,10,20}) |

Each registry entry also carries `"tickers": {"universe": "sp500"}`.

## 2. Universe (exact tickers and roles)

The per-algorithm "universe" role = the PIT index (default `sp500`;
allowed `sp500 | nasdaq100 | dow30`). The traded pool is **PIT S&P 500
members at the test start** (via `data.investable_universe.members_on`),
intersected with tickers having **complete open AND close history** in
`data/<index>_ohlcv.parquet`. The papers' NYSE(O)/NYSE(N)/TSE/DJIA/MSCI
benchmark datasets are NOT used. SPY in `DATA_SOURCES` is a runner-panel
placeholder only.

## 3. Data inputs and point-in-time timing

- **OHLCV panel:** `data/<index>_ohlcv.parquet` (Open, Close), self-loaded;
  missing file raises a loud `RuntimeError` naming the
  `data/pull_ohlcv.py` rebuild command.
- **Execution — next-OPEN (Maulin's rule):** signal at close t → hold old
  portfolio overnight t→t+1 → trade to new weights at open t+1 paying
  `gamma` (2 bps) on turnover from the drifted portfolio → hold new
  weights intraday t+1. P&L = overnight × intraday gross relatives.

## 4. Signal computation (per algorithm)

**CORN** (`_CORNState`, w, rho = 0.10): correlation similarity set
`C = { i : corr(x_{i−w}^{i−1}, x_{t−w+1}^{t}) ≥ rho }` on flattened
w-day relative windows (vectorized via strided views; centered-window
norms cached per candidate). Then plays the log-optimal portfolio on
the similarity set's next-day relatives, approximated by **50
exponentiated-gradient iterations** from uniform (eta = 0.1) — the
paper's exact log-optimal solve is deliberately replaced (see §11).
Empty similarity set → hold the previous portfolio (frozen).

**RMR** (`_RMRState`, w = 5/10, eps = 5.0): prediction = L1 (geometric)
median of the last w closes via the Modified Weiszfeld algorithm
(max 200 iterations, tol 1e-8; falls back to the componentwise median
on non-convergence — do not simplify this away). PA update (paper's
Algorithm 2, same form as OLMAR):

```
b_{t+1} = b_t − min(0, (x̃·b_t − eps)/‖x̃ − x̄·1‖²)·(x̃ − x̄·1),  projected to simplex
```

**WMAMR** (`_WMAMRState`, w = 5/10, eps = 10.0): predicted relative
from a linearly-weighted moving average of the last w closes
(weights w, w−1, …, 1, normalized — recent prices weighted more),
then the same OLMAR-style PA update.

**UP** (`_UPState`): Cover's universal portfolio over a finite expert
set: uniform + all m single-stock CRPs + `n_rand` Dirichlet(1) random
CRPs (seed = 0). Each expert accrues hypothetical wealth; wealth tracked
in log space with max-subtraction to avoid underflow over 2500+ days;
tomorrow's portfolio = wealth-weighted expert mix.
`b^U_{t+1} = Σ_ω b^ω W_t(b^ω) / Σ_ω W_t(b^ω)`. The simplex integral is
intractable at m = 400 — the finite set is by necessity, not a
simplification to remove.

**EG** (`_EGState`, eta = 0.05 / 0.5):
`b_{t+1,j} = b_{t,j}·exp(η·x_{t,j}/(b_t·x_t)) / Z_t`; exponent clipped
to ±50 for numerical safety.

**TPPT** (`_TPPTState`, w = 5, eps = 1.0, flat band 0.5%): three-state
trend classifier per stock from `dev = p_t/MA_w − 1`: uptrend (dev >
+0.5%) → follow-the-winner prediction `x̃ = x_t`; downtrend (dev <
−0.5%) → follow-the-loser `x̃ = MA_w/p_t`; flat → `x̃ = 1`. Then the PA
update with eps = 1.0 (PAMR-style: rebalance only when predicted return
< 1). `tppt_ens` (`_TPPTEnsState`) wealth-weights three TPPT experts
over w ∈ {5, 10, 20}. Expert scoring is causal: on each day, every
expert is first scored on today's return with the portfolio it chose
yesterday (held coming into today); only then are the experts updated
with today's data, and their new portfolios are mixed by the updated
wealths. (Fixed Nov 17, 2026 — previously each expert's
same-day-updated portfolio was scored on the very return it had just
been fitted to, an in-sample weighting.)

## 5. Per-mode parameter table

See §1. Global: `GAMMA = 0.0002` (2 bps on turnover),
`WARMUP = 30` trading days (uniform hold) so CORN/RMR/WMAMR/TPPT
windows and UP expert wealths have history; the papers do not specify
a warmup.

## 6. Rebalance schedule and execution timing

- **Rebalance frequency:** daily. Each state machine learns from the
  close-to-close relative `x_t` and outputs the portfolio `b_{t+1}`
  for the next day.
- **Signal → execution:** next-OPEN (signal at close t, trade at open
  t+1). The main loop uses the state machine's `.b` (the portfolio
  chosen from data through yesterday's close — no lookahead) as
  `b_next`, trades at open t+1 from the drifted portfolio, then
  observes day t+1's close-to-close move for tomorrow's decision.
  `res.execution = "open"`, `res.daily_turnover`, `res.equity_net`
  (net of costs) attached. The engine's own P&L is authoritative.

## 7. Warmup and start of track record

30 uniform-hold trading days before trading (states observe during
warmup). The universe is fixed at the panel start (PIT members then) —
names are NOT re-selected through the run.

## 8. Panel contract

`PIT_MANAGED_UNIVERSE = True` — the strategy self-loads its own OHLCV
panel from `data/<index>_ohlcv.parquet` and ignores the runner's price
panel. It does not override `Algo.prepare_panel`; the contract is moot
because the panel it consumes is its own. Gate-4 ticker discovery
treats it as exempt (declares only SPY in DATA_SOURCES but trades the
index members — expected and documented).

## 9. Reference results (for validation, not for fitting)

Our own measured numbers: **not recorded per-mode in the docstring —
re-run before quoting.** Per-mode figures (2015→2026, sp500, 2 bps,
open execution) live in `data/olps_extended_validation_20261012.csv`.
The docstring's DRAWDOWN ANATOMY records observed episodes: CORN COVID
−40.79%; RMR/WMAMR secular grind −86% to −91% (troughs 2023-10/11);
`rmr_w10` 27.56% CAGR driven by a few massive single-day reversals
(+74.6% best day, −52.4% worst); UP COVID −37.49%; EG COVID −40.58%;
TPPT COVID −40.58%.

Runner after the Nov 14 #100 fill-aware-X fix (Nov 11 data vintage;
verified to reproduce the honest next-open equity_net to machine
precision; identical to the Oct 12 standalone validation CSV):

- `corn`: **10.49% CAGR / −40.79% MaxDD** (before: 10.40% / −40.87%).
- `corn_w10`: **10.49% CAGR / −40.78% MaxDD** (before: 10.39% / −40.87%).
- `eg`: **10.56% CAGR / −40.58% MaxDD** (before: 10.45% / −40.66%).
- `eg_agg`: **11.87% CAGR / −38.63% MaxDD** (before: 11.65% / −38.71%).
- `rmr_w10`: **27.52% CAGR / −86.61% MaxDD** (before: 34.86% / −82.76% —
  the old close-to-close X overstated it by 7.3pp).
- `tppt`: **10.51% CAGR / −40.58% MaxDD** (before: 10.35% / −40.67%).
- `tppt_ens`: **10.73% CAGR / −39.60% MaxDD** (before: 10.48% / −39.67%).
- `up`: **13.77% CAGR / −37.49% MaxDD** (before: 13.66% / −37.57%).
- `up_norand`: **14.44% CAGR / −36.84% MaxDD** (before: 14.34% / −36.91%).
- `wmamr`: **0.72% CAGR / −91.49% MaxDD** (before: 7.37% / −90.20% —
  overstated by 6.7pp).
- `wmamr_w10`: **15.93% CAGR / −88.62% MaxDD** (before: 22.64% / −87.46% —
  overstated by 6.7pp).

Paper headlines (cited, NOT verified — papers' datasets unavailable):
CORN beats the market index and best stock "substantially" on the
classic datasets; RMR "significantly" beats PAMR/CWMR/OLMAR; UP
asymptotically matches the best CRP in hindsight; EG has the O(√T)
regret bound.

## 10. Known deviations from the source

1. Next-OPEN execution; all papers assume close-to-close.
2. Universe: PIT S&P 500 ∩ complete OHLC history — NOT the papers'
   benchmark datasets.
3. CORN: paper's exact log-optimal solve on the similarity set
   replaced by 50 EG steps from uniform (eta = 0.1); empty similarity
   set → hold previous portfolio.
4. RMR: Modified Weiszfeld capped at 200 iterations, tol 1e-8; fallback
   to componentwise median on non-convergence.
5. UP: finite experts, wealth in log space; EG: no uniform-mixing
   variant (paper's "no junk bonds" theorem condition).
6. Warmup 30 trading days (papers: none specified).

## 11. Honest ambiguity flags

- **CORN's 50-step EG log-optimal approximation is deliberate** — do
  not replace it with a single EG step and call it the paper's optimum.
- **WMAMR eps = 10, w = 5 are OLMAR's settings**, not confirmed from
  the WMAMR paper — flagged as reconstruction from secondary
  descriptions.
- **TPPT eps = 1.0 is PAMR-style**, a reconstruction choice; the flat
  band 0.5% and three-state classifier are from the paper's
  abstract/title description, not verified text.
- `from_registry(mode)` sets `index` from
  `cfg["tickers"]["universe"]` (default sp500); the registry's tickers
  dict is a single-key `{"universe": "sp500"}` role.

## 12. Pseudocode

```
INPUT: Open/Close panels for PIT index members (complete history)
X[:,d] = close_{d+1}/close_d
state = make_state(mode); b_hat = uniform
warmup: 30 days, states observe, hold uniform
for t in 30 .. n_days-2:
    b_next = state.b.copy()                      # decided from data through close t
    o_rel = open_{t+1}/close_t;  on_ret = b_hat . o_rel
    b_open = drift(b_hat, o_rel)
    turnover[t+1] = |b_next - b_open|.sum()/2
    c_rel = close_{t+1}/open_{t+1};  id_ret = b_next . c_rel
    b_hat = drift(b_next, c_rel)
    state.step(X[:, t] [, closes_{t+1}])          # observe for tomorrow
    B_d[t] = b_next
rets_net = (1 + on_ret*id_ret - 1) * (1 - gamma*turnover) - 1
equity_net = cumprod(1 + rets_net)
```

## Quarantined modes (Oct 31, 2026)

rmr moved to `research/sandbox/sandbox_strategy_olps_extended.py` — see `research/sandbox/QUARANTINE.md` for per-mode reasons and Oct 30 run numbers. The mode tables above describe the modes as built; they no longer run in the root library.
