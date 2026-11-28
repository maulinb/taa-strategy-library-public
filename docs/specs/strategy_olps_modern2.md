# Implementation Spec — Modern OLPS II (DONS / AICTR / PPTA)

**File:** `strategy_olps_modern2.py` (class `OLPSModern2`)
**Source:** three papers, all labeled RECONSTRUCTION FROM PAPER DESCRIPTION:
- "Damped Online Newton Step for Portfolio Selection" (2022, arXiv:2202.07574) — DONS.
- D.-Q. Dai, C.-X. Ren, K.-K. Huang, Z.-R. Lai, "Adaptive input and composite trend representation (AICTR) for portfolio selection" — abstract + secondary sources only; full text not accessible.
- "A novel adjusted learning algorithm for online portfolio selection using peak price tracking approach" (ScienceDirect, open access) — PPTA / PPTA-NPM.

**Replication status:** reconstruction (labeled; two of three papers only partially accessible). No published-figure replication claimed.
**Spec scope:** all six modes in `MODE_REGISTRY`.

## 1. Modes

| Mode | Algorithm | damping | eta (barrier) | k (softmax sharpness) | switch_win | lam | w |
|---|---|---|---|---|---|---|---|
| `dons` | Damped Online Newton Step | 0.5 | 1.0 | — | — | — | — |
| `dons_agg` | Damped ONS (aggressive) | 0.8 | 2.0 | — | — | — | — |
| `aictr` | AICTR (adaptive RBF) | — | — | 5.0 | 20 | — | (10, internal) |
| `aictr_sharp` | AICTR (sharper tilt) | — | — | 10.0 | 20 | — | (10, internal) |
| `ppta` | Peak Price Tracking | — | — | — | — | 0.5 | 10 |
| `ppta_w20` | Peak Price Tracking (w=20) | — | — | — | — | 0.5 | 20 |

Modes differ only in the state machine and its parameters; engine, universe, execution are shared.

## 2. Universe (exact tickers and roles)

Ticker role (per-algorithm, declared in `MODE_REGISTRY`): `"universe": "sp500"`.
PIT S&P 500 members as of the panel's first date, intersected with tickers
having complete Open **and** Close history in `data/<index>_ohlcv.parquet`.
Requires ≥2 tickers. Static (fixed at panel start).

## 3. Data inputs and point-in-time timing

- **Prices:** daily Open and Close from the self-loaded `data/<index>_ohlcv.parquet`.
- DONS uses close-to-close relatives; AICTR and PPTA additionally receive
  today's close prices (`_needs_px = algo in ("aictr", "ppta")`).
- No lookahead: all state updates use data through close `t` only.

## 4. Signal computation (per day t)

**DONS (`_DONSState`):** Newton iterate `w` (init `1/n`), `A = eta·I`, `t` counter.
Per step: `bx = w·x`, `inv = 1/max(bx,1e-12)`; gradient of
`−log(w·x) − eta·Σlog(w_i)`: `grad = −x·inv − eta/max(w,1e-12)`;
`A += (xxᵀ)·inv²`; `nstep = solve(A, grad)` (fallback: `grad/(diag(A)+1e-8)`
on singular); `w ← w − damping·nstep`, clipped at 1e-6, renormalized.
**Uniform mixing:** `T = t+1`, `mix = 1/(n·T)`, `b = (1 − 1/T)·w + mix`,
renormalized (matches the paper's `u_{t+1} = (1−1/T)·w + 1/(dT)`).

**AICTR (`_AICTRState`):** keeps trailing `w+1 = 11` closes (`w=10` hard-coded
internally — see §12). Features per asset on the `(n, w+1)` window:
rep 0 = SMA deviation `(last−sma)/sma`, rep 1 = momentum `last/first − 1`,
rep 2 = negative realized vol. Each day with ≥ `w+2` closes, scores the three
representations by trailing directional hit-rate (predicted vs actual
`sign(x−1)`, history capped at `switch_win=20`); once all three have ≥5
observations, the active representation switches to the argmax. Prediction:
rep 0 → `1 − tanh(f·10)·0.02` (mean-reversion); rep 1 → `1 + tanh(f·10)·0.02`
(trend); rep 2 → `1 + (f − mean(f))·2` (low-vol tilt). Portfolio =
`softmax(k·log(pred))`, `k = 5.0` (`aictr`) or `10.0` (`aictr_sharp`).

**PPTA (`_PPTAState`):** keeps trailing `w` closes (10 or 20 by mode).
`peak = max` over window; `peak_ratio = last/peak` (≤1);
`mom = last/first − 1`. Predicted relative:
`pred = 1 + lam·(1 − peak_ratio)·0.05 + (1−lam)·tanh(mom·5)·0.03`,
`lam = 0.5`. **NPM-style cost gate:** if `max|pred − 1| < 2·gamma` → hold the
current portfolio (no trade). Else `weights ∝ max(pred − 1, 0)`, normalized.

## 5. Portfolio construction

All states return simplex vectors — **long-only, fully invested, no leverage**.
PPTA's cost gate can produce concentrated long-only books; DONS's mixing keeps
all weights ≥ `mix/(...) > 0` (no exact zeros).

## 6. Tie-breaking and comparison-edge summary

- AICTR representation switch: `argmax` on trailing hit-rates; ties break to
  the lowest index (rep 0, SMA deviation).
- PPTA gate uses strict `<`; edge exactly at `2·gamma` trades.
- No cross-asset ranking; universe order does not affect weights.

## 7. Costs

`gamma = 0.0002` (2 bps): `r_net = (1 + r_gross)·(1 − gamma·turnover) − 1`,
`turnover = Σ|b_next − b_open| / 2`. PPTA additionally uses gamma in its
cost gate.

## 8. Warmup, validity, panel contract, rebalance

- **Warmup:** first `WARMUP = 30` trading days held uniform while the state
  observes.
- **Rebalance:** daily, **next-open**: `b_{t+1}` decided at close `t`; overnight
  on old weights; trade at `open_{t+1}` paying gamma; intraday on new weights.
- **Panel contract (Oct 18, 2026):** `PIT_MANAGED_UNIVERSE = True`; the strategy
  **self-loads** `data/<index>_ohlcv.parquet`. No `Algo.prepare_panel`
  override; the runner's default panel contract is effectively moot.
- Result: `mode`, `execution = "open"`, `daily_turnover`, `equity_net`,
  `tickers_used`.

## 9. Reference results (for validation, not for fitting)

Runner after the Nov 14 #100 fill-aware-X fix (Nov 11 data vintage;
verified to reproduce the honest next-open equity_net to machine
precision):

- `dons`: **5.15% CAGR / −39.38% MaxDD** (2015-01-02 → 2026-10-09).
  Before the fix the runner reported 9.38% / −38.49%.
- `dons_agg`: **4.56% CAGR / −37.91% MaxDD**. Before: 9.52% / −35.93%.
- `aictr`: **10.25% CAGR / −40.18% MaxDD**. Before: 10.21% / −40.29%.
- `aictr_sharp`: **9.99% CAGR / −39.66% MaxDD**. Before: 10.05% / −39.74%.
- `ppta`: **5.19% CAGR / −35.48% MaxDD**. Before: 7.20% / −30.31%.
- `ppta_w20`: **11.31% CAGR / −27.56% MaxDD**. Before: 10.64% / −25.92%.

No own CAGR/Sharpe/MaxDD figures are recorded in the module docstring —
**not recorded in docstring — re-run before quoting**. Results CSV:
`research/olps_modern2_20261012.csv` (per the docstring; verify it exists
before citing).

## 10. Known deviations from the papers

1. **Execution:** next-open vs papers' close-to-close.
2. **Universe:** PIT S&P 500 ∩ complete-history tickers, not papers' datasets.
3. **DONS:** the paper's exact self-concordant barrier constants are replaced
   by a standard log-barrier (`eta=1.0`) with damped steps; uniform mixing
   applied as written in the paper.
4. **AICTR:** Gaussian RBF abstraction over 3 trend features; representation
   switch by trailing-20d directional hit rate; portfolio =
   `softmax(k·predicted_relatives)`. Paper params approximated from
   abstract/secondary sources.
5. **PPTA:** `lambda=0.5` is the implementation's choice; the NPM leg is
   approximated by the cost-aware threshold gate (hold unless edge > 2·gamma).
6. **Warmup:** 30 days uniform; papers specify none.

## 11. Pseudocode

```
INPUT: self-loaded daily Open/Close panel (data/<index>_ohlcv.parquet)
U = PIT sp500 members at panel start ∩ complete-history tickers
state = DONS(damping,eta) | AICTR(k,switch_win) | PPTA(lam,w,gamma)   # by mode
hold uniform for first 30 days while state observes
for each day t from 30 to T-2:
    b_next = state.b
    overnight = open_{t+1}/close_t; trade at open with gamma cost
    intraday  = close_{t+1}/open_{t+1}; hold b_next
    state.step(X[t])            # + closes P[:,t+1] for aictr/ppta
r_net(d) = overnight*intraday - 1, with (1 - gamma*turnover) drag
```

## 12. Notes / ambiguity flags

- ⚠️ **Code vs docstring/params (follow the code):** `_AICTRState`'s window
  `w=10` is a **hard-coded constructor default**, not read from `MODE_PARAMS`
  (both aictr modes run w=10 internally; the mode table's "w (10, internal)"
  reflects this). The constructor default `self.w = p.get("w", 10)` on the
  Algo is only used by PPTA. Mark "needs review" if parameterization is intended.
- DONS modes likewise carry an unused `self.w=10` default; harmless.
- `_DONSState.b` after mixing always sums to 1 by construction (mix + (1−1/T)
  of a renormalized `w`); the final `b /= b.sum()` guards float drift.
- Module `__main__` block: construction smoke tests + synthetic unit tests
  for DONS/AICTR/PPTA.
