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
Resolves at run time to a **rolling point-in-time membership** (#21, Nov 14
2026): a name is decision-active on day `t` iff it is an S&P 500 member as
of `t` (membership spells in `data/membership/sp500.csv`, renames mapped via
`canonical_alias`) AND has valid Open and Close at `t+1` (so the trade at
open `t+1` is possible); it is hold-active past close `t` iff it is a
member at `t` with valid Close at `t` and at `t+1` (so a name whose last
valid close is `t` exits with its weight redistributed at that close).
State dimension = union of ever-decision-active names (613 on the
2015-2026 panel; 396-505 active/day; median 475). Requires ≥2 tickers.
Membership date convention: as of the DECISION date `t`; data validity as
of the trade/hold dates. Names not trading on a day observe a flat (1.0)
close-to-close relative so the state never sees NaN.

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

- **Warmup:** first `WARMUP = 30` trading days held at uniform `1/n` over the
  names active each day (masked + renormalised like the main loop) while the
  state observes (steps on) daily relatives.
- **Rebalance:** daily, **next-open** (same engine as `strategy_olps_extended.py`):
  `b_{t+1}` decided at close `t`; overnight on old weights; trade at
  `open_{t+1}` paying gamma; intraday on new weights.
- **Reporting basis (known discrepancy, disclosed Nov 17, 2026):** the
  next-open model above is the engine's internal accounting
  (`equity_net`, gamma = 2bps on turnover). Library-reported results are
  recomputed by the runner from the returned `B_d` / `X_d`; `X_d` is
  plain close-to-close relatives, so the reported series is
  **close-execution and costless**. `equity_net` is a validation
  reference only and is NOT the reported series. Unlike the sibling
  OLPS files, this file does not encode `equity_net` into `X_d`
  (no fill-aware X; see the docstring's REPORTING BASIS note).
- **Panel contract (Oct 18, 2026):** `PIT_MANAGED_UNIVERSE = True`; the strategy
  **self-loads** `data/<index>_ohlcv.parquet`. It does not override
  `Algo.prepare_panel`; the runner's default panel contract is effectively
  moot (runner supplies only a minimal frame).
- Result carries `mode`, `execution = "open"`, `daily_turnover`, `equity_net`,
  `tickers_used`.

## 9. Reference results (for validation, not for fitting)

Runner trial Nov 14–15 2026 (issue #21, rolling-PIT 613-name universe),
runner-reported basis (close-execution, costless — see §8 reporting
basis), 2015-01-02 → 2026-10-09, 7/7 modes, 0 skipped.
Before = Nov 11 2026 full run on the survivorship-biased 397-name
fixed universe. (CAGR / Sharpe / MaxDD.)

| mode | before | after |
|---|---|---|
| aa | 13.97% / 0.74 / −26.34% | 11.74% / 0.609 / −37.03% |
| fu | 13.97% / 0.74 / −26.32% | 11.74% / 0.609 / −37.03% |
| ogu | 29.73% / 0.49 / −44.33% | 11.23% / 0.345 / −58.82% |
| ogu_agg | 37.55% / 0.53 / −43.34% | 3.94% / 0.104 / −73.81% |
| onu | 10.47% / 0.27 / −44.07% | 5.40% / 0.208 / −60.21% |
| flh | 10.40% / 0.56 / −29.04% | 9.50% / 0.522 / −40.12% |
| flh_wide | 10.40% / 0.56 / −29.04% | 9.51% / 0.522 / −40.12% |

The 37.55% ogu_agg figure was almost entirely survivorship bias, as
issue #21 predicted. Worst drawdowns (after): aa/fu COVID −37.03%
(2020-02-19 → 2020-03-23 → 2020-08-28); ogu −58.82% 4-year grind
(2020-06-08 → 2024-04-15 → 2026-01-22); ogu_agg −73.81%
(2020-06-08 → 2024-11-18 → 2026-05-29); onu −60.21% (2020-01-16 →
2025-04-08 → 2025-11-10); flh/flh_wide COVID −40.12% (2020-02-12 →
2020-03-23 → 2020-11-09). S&P 500 benchmark over the same window:
10.74% CAGR / −55.19% MaxDD. flh and flh_wide are near-identical.
Results CSV: `data/final_summary_report.strategy_olps_meta.csv`
(runner trial); the docstring's old `research/olps_meta_20261012.csv`
reference does not exist in the live checkout and was removed.

## 10. Known deviations from the papers

1. **Execution:** the engine models next-open vs the papers'
   close-to-close, but library-reported results are close-execution and
   costless (the runner recomputes from `B_d` / `X_d`; the engine's
   next-open, 2bps-costed `equity_net` is not the reported series) —
   known discrepancy, disclosed Nov 17, 2026 (see §8).
2. **Universe:** rolling PIT S&P 500 membership (#21) — see §2; previously
   PIT members at panel start ∩ complete-history tickers (survivorship-biased,
   397 names; ogu_agg 37.55% CAGR on that universe). Still not the papers'
   datasets.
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
U = rolling PIT membership (#21): D[t] = members at t with valid open+close
    at t+1 (decision-active); H[t] = members at t with valid close at t
    and t+1 (hold-active); state dimension = union of ever-active names
X[d] = close_{d+1}/close_d, NaN -> 1.0 for names not trading that day
state = per-mode state machine (aa/fu/ogu/onu/flh)
hold uniform over active names for first 30 days while state.steps on X
for each day t from 30 to T-2:
    b_next = mask_renorm(state.b, D[t])                  # through close t
    overnight = open_{t+1}/close_t on b_hat (masked to H[t] at close t)
    trade at open, gamma*turnover
    intraday  = close_{t+1}/open_{t+1} on b_next; hold b_next
    b_hat = mask_renorm(drift(intraday, b_next), H[t+1]) # exits at close t+1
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
