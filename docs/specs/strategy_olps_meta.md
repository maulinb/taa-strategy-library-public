# Implementation Spec — Meta-Learning OLPS (AA / Fast Universalization / OGU / ONU / FLH)

**File:** `strategy_olps_meta.py` (class `OLPSMeta`)
**Source:** five sources, all labeled RECONSTRUCTION FROM SURVEY DESCRIPTION (Li & Hoi, arXiv:1212.2129):
- Vovk (1990) / Vovk & Watkins (1998), Aggregating Algorithm (AA): wealth-weighted mixture over finite expert set of constant rebalanced portfolios (eta=1).
- K. Akcoglu et al., "Fast universalization" (2002, 2004): expert-mixture over a Dirichlet CRP pool.
- P. Das, N. Banerjee (2011), Online gradient updates / Online Newton updates (OGU / ONU).
- E. Hazan, C. Seshadhri, "Efficient learning algorithms for changing environments" (2009), Follow the Leading History (FLH).

**Replication status:** reconstruction (labeled, not verified against paper numbers).
**Spec scope:** all seven modes in `MODE_REGISTRY`.

## 1. Modes

| Mode | Algorithm | eta | n_rand (Dirichlet CRPs) | max_live learners |
|---|---|---|---|---|
| `aa` | Aggregating Algorithm (Vovk) | 1.0 | 50 | — |
| `fu` | Fast Universalization | 1.0 | 50 | — |
| `ogu` | Online Gradient Updates | 0.5 | 0 | — |
| `ogu_agg` | Online Gradient Updates (aggressive) | 1.0 | 0 | — |
| `onu` | Online Newton Updates | 1.0 | 0 | — |
| `flh` | Follow the Leading History | 1.0 | 0 | 8 |
| `flh_wide` | Follow the Leading History (wide) | 1.0 | 0 | 16 |

Modes differ only in the state machine (`_ExpertMixtureState` for aa/fu,
`_OGUState`, `_ONUState`, `_FLHState`); engine, universe, and execution are shared.

## 2. Universe (exact tickers and roles)

Ticker role (per-algorithm, declared in `MODE_REGISTRY`): `"universe": "sp500"`.
Resolves at run time to **PIT S&P 500 members as of the panel's first date**
(`members_on("sp500", first_date)`, fallback 1996-01-01), intersected with
tickers having complete (all-non-NaN) Open **and** Close history in
`data/<index>_ohlcv.parquet`. Requires ≥2 tickers. Static (fixed at panel
start).

## 3. Data inputs and point-in-time timing

- **Prices:** daily Open and Close from the self-loaded `data/<index>_ohlcv.parquet`.
- **Signal uses close-to-close relatives** `x_t = close_t / close_{t-1}`.
- **No lookahead:** the state machine only observes relatives for days that
  have closed; `b_{t+1}` is decided from data through close `t`.

## 4. Signal computation (per day t)

**AA / FU (`_ExpertMixtureState`, n_rand=50):**
Experts = uniform CRP + `n` single-stock CRPs + 50 random Dirichlet(1) CRPs
(AA: seed 0; FU: seed 1 — the only code-level difference between the two).
Hypothetical log-wealth per expert: `logW += log(max(expert·x, 1e-12))`,
recentered by the max. Portfolio = `softmax`-like wealth weighting
`w ∝ exp(eta·(logW − max logW))` applied to the expert portfolios, then
`simplex_proj`.

**OGU (`_OGUState`):** projected gradient ascent on log-wealth:
`b ← simplex_proj(b + eta·x / max(b·x, 1e-12))`, eta = 0.5 (`ogu`) or 1.0
(`ogu_agg`).

**ONU (`_ONUState`, beta=1.0):** `A ← A + (xxᵀ)/(b·x)²` (A init `I`);
`step = solve(A, x/(b·x)) / beta` (fallback to diagonal scaling on singular
A); `b ← simplex_proj(b + step)`. The A-norm projection is approximated by a
Euclidean simplex projection of `b + step` (documented simplification in code).

**FLH (`_FLHState`):** maintains a pool of `_ONSLearner` instances
(beta=1.0, delta=0.125); a new learner is appended each day; every learner
steps on `x`; the pool is pruned to `max_live` by cumulative log-wealth
(`flh`: 8, `flh_wide`: 16); portfolio = wealth-weighted average of learners'
portfolios, then `simplex_proj`. The `_ONSLearner` update: `A += (xxᵀ)/(b·x)²`,
accumulated gradient `_p += x/(b·x)`, `b ← simplex_proj(delta·solve(A, _p))`.

## 5. Portfolio construction

All states return simplex vectors — **long-only, fully invested, no leverage**.

## 6. Tie-breaking and comparison-edge summary

- FLH pruning uses `argsort(-wealth)`; exact-wealth ties order by learner index
  (older learner first) — stable but arbitrary; not expected to matter at scale.
- No cross-asset ranking, so universe order has no effect on weights.

## 7. Costs

`gamma = 0.0002` (2 bps): `r_net = (1 + r_gross)·(1 − gamma·turnover) − 1`,
`turnover = Σ|b_next − b_open| / 2`.

## 8. Warmup, validity, panel contract, rebalance

- **Warmup:** first `WARMUP = 30` trading days held at uniform `1/n` while the
  state observes (steps on) daily relatives.
- **Rebalance:** daily, **next-open** (same engine as `strategy_olps_extended.py`):
  `b_{t+1}` decided at close `t`; overnight on old weights; trade at
  `open_{t+1}` paying gamma; intraday on new weights.
- **Panel contract (Oct 18, 2026):** `PIT_MANAGED_UNIVERSE = True`; the strategy
  **self-loads** `data/<index>_ohlcv.parquet`. It does not override
  `Algo.prepare_panel`; the runner's default panel contract is effectively
  moot (runner supplies only a minimal frame).
- Result carries `mode`, `execution = "open"`, `daily_turnover`, `equity_net`,
  `tickers_used`.

## 9. Reference results (for validation, not for fitting)

No own CAGR/Sharpe/MaxDD figures are recorded in the module docstring —
**not recorded in docstring — re-run before quoting**. The docstring's
DRAWDOWN ANATOMY is qualitative only (mixture-method false tracking, OGU/ONU
reversal whipsaws, FLH regime-break clustering); "specific dates/depths are
in the results CSV." Results CSV: `research/olps_meta_20261012.csv` (per the
docstring; verify the file exists before citing).

## 10. Known deviations from the papers

1. **Execution:** next-open vs the papers' close-to-close.
2. **Universe:** PIT S&P 500 ∩ complete-history tickers, not the papers' datasets.
3. **AA/FU expert sets are finite** (uniform + single-stock + 50 Dirichlet CRPs);
   the papers' theory uses richer sets. AA and FU share one code path
   (different RNG seed only) — labeled as such in code.
4. **FLH base learners:** the file implements its own ONS-style `_ONSLearner`
   (see §12 flag); pruning keeps top-8 (or 16) by wealth.
5. **ONU:** Euclidean simplex projection substitutes for the A-norm projection.
6. **Warmup:** 30 days uniform hold; the papers specify none.

## 11. Pseudocode

```
INPUT: self-loaded daily Open/Close panel (data/<index>_ohlcv.parquet)
U = PIT sp500 members at panel start ∩ complete open+close history tickers
X[d] = close_{d+1}/close_d
state = per-mode state machine (aa/fu/ogu/onu/flh)
hold uniform 1/n for first 30 days while state.steps on X
for each day t from 30 to T-2:
    b_next = state.b                                     # through close t
    overnight = open_{t+1}/close_t; trade at open, gamma*turnover
    intraday  = close_{t+1}/open_{t+1}; hold b_next
    state.step(X[t])
r_net(d) = (overnight*intraday - 1) with (1 - gamma*turnover) drag
```

## 12. Notes / ambiguity flags

- ⚠️ **Code vs docstring (follow the code):** the docstring says "FLH base
  learners use the ONS update from strategy_olps_classic (Agarwal et al.)"
  and "max 8 live instances," but the file defines its own local
  `_ONSLearner` class and does **not** import `strategy_olps_classic`;
  `max_live` is 8 for `flh` but 16 for `flh_wide`. The implementation spec
  above follows the code. Mark the docstring line "needs review."
- `_ExpertMixtureState` log-wealth recentering (`logW -= max`) keeps the
  *relative* weights correct (eta multiplies the offset, which cancels) —
  behavior as spec'd.
- The module `__main__` block runs synthetic-data unit tests for all four
  state classes.
