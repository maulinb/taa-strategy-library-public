# Implementation Spec — Follow-the-Leader OLPS family (BCRP / FTL / FTRL / VRP)

**File:** `strategy_olps_ftl.py` (class `OLPSFTL`)
**Source:**
- Gaivoronski & Stella, "Stochastic nonstationary portfolio optimization,"
  2000 (FTL; VRP). Status (ftl / vrp modes): RECONSTRUCTION FROM SURVEY
  FORMULAS (Li & Hoi, arXiv:1212.2129, Sec. 3.2.3).
- Agarwal, Hazan, Kale, Schapire, "Algorithms for portfolio management
  based on the Newton method," ICML 2006 (FTRL). Status (ftrl mode):
  RECONSTRUCTION FROM SURVEY FORMULA (Li & Hoi survey Eq. 6/7), beta = 1.0.
- Kelly (1956); Cover (1991) (BCRP). Status (bcrp mode): FAITHFUL
  DEFINITION, HINDSIGHT BENCHMARK — by construction it peeks at the full
  sample; NOT a tradable strategy.

**Replication status:** labeled reconstruction; no verified replication is
claimed (the papers' datasets are unavailable).
**Spec scope:** all 4 modes in `MODE_REGISTRY`.
**Spec history:** this spec was created Nov 17, 2026, together with the
Pattern-A fill-aware-X fix (§8); the file previously had no spec.

## 1. Modes

Global constants: `GAMMA = 0.0002` (2 bps), `WARMUP = 30` trading days,
`OPT_CAP = 756` (cap on the sample length used in log-optimal solves).

| Mode | `algo` | beta | window | Solve sample | Solve cadence | Registry label |
|---|---|---|---|---|---|---|
| `bcrp` | `bcrp` | 0.0 | — (full sample) | full sample, last 756d if longer | once, at construction | Best CRP (hindsight benchmark -- NOT tradable) |
| `ftl` | `ftl` | 0.0 | None (expanding prefix) | last min(t, 756) days | daily | Follow the Leader (expanding log-optimal) |
| `ftrl` | `ftrl` | 1.0 | None (expanding prefix) | last min(t, 756) days | daily | Follow the Regularized Leader (L2, beta=1) |
| `vrp_w60` | `vrp` | 0.0 | 60 | last 60 days | daily | Variable Rebalanced Portfolio (W=60) |

`MODE_REGISTRY` is built by comprehension over `MODE_PARAMS`: each entry is
`{"algo": "OLPSFTL", "tickers": {"universe": "sp500"}, "params": {"mode": key},
"description": <label>}`. The constructor additionally accepts `index`
(default `"sp500"`; one of `sp500|nasdaq100|dow30`) and a `gamma` override;
`from_registry` sets `index` from the registry `"universe"` ticker role.

## 2. Universe (exact tickers and roles)

Ticker role (per-algorithm, declared in `MODE_REGISTRY`): `"universe": "sp500"`.
At run time (`_universe`): PIT index members as of the panel's first date
(`members_on(index, start)`; falls back to `members_on(index, "1996-01-01")`
if that returns empty), intersected with tickers having complete Open AND
Close history in `data/<index>_ohlcv.parquet`. Requires ≥2 tickers, else
`_run_open` raises. Static (fixed at panel start).

## 3. Data inputs and point-in-time timing

- **Prices:** daily Open and Close from `data/<index>_ohlcv.parquet`,
  loaded directly by `_load_ohlcv` (`pd.read_parquet`; NOT via
  `ensure_cache`). `DATA_SOURCES` declares `parquet: ["sp500_ohlcv.parquet"]`
  and `yahoo: ["SPY"]`.
- **Panel contract:** `PIT_MANAGED_UNIVERSE = True` (loads its own panel;
  the runner supplies a minimal frame); `PRICE_TYPE = "absolute"`.
- **Timing (no lookahead):** the portfolio `b_next` held on day t+1 is the
  state after observing close-to-close relatives through close t. Day
  t+1's relative `X[:, t]` is observed (`state.step`) only after day t+1
  has closed and its returns have been booked.

## 4. Signal computation (per day t)

All online modes share one objective, maximized over the simplex:

```
max_b  sum_tau log(b . x_tau)  -  (beta/2) * ||b||^2
```

- **Solver** (`_log_optimal`): softmax(z) parameterization + L-BFGS-B
  (`maxiter=200`, `ftol=1e-9`), warm-started from the previous day's
  portfolio. On optimizer failure / non-finite result: fall back to
  uniform `1/n` (prints a warning).
- **D11 vertex guard (Nov 2026, audit finding D11):** after the warm
  solve, the result is compared against the best of {warm start, uniform,
  every single-asset vertex} under the same objective. If a candidate
  beats it, the solver re-solves from the softened best candidate
  (0.9·best + 0.1·uniform) and from uniform (`gtol=1e-12`, `maxiter=300`)
  and returns the best portfolio by objective — so the returned portfolio
  is never worse than the best single stock on the sample. On days the
  warm solve is already best, the result is bit-identical to the pre-guard
  solve.
- **States:** `_FTLState` appends each observed relative and re-solves
  daily; its solve sample is `hist[-OPT_CAP:]` when `window is None`
  (ftl/ftrl) or `hist[-window:]` (vrp). `_BCRPState` solves once on the
  full sample (`maxiter=500`; last `OPT_CAP` columns if the sample is
  longer) and holds that mix constant.

## 5. Portfolio construction

Solver output is projected onto the simplex (`simplex_proj`) — long-only,
fully invested. Between trades the held portfolio drifts with the price
relatives (`_drift`: `b * x / (b . x)`; if the denominator is 0 the
portfolio is returned unchanged).

## 6. Tie-breaking and comparison-edge summary

- Vertex-guard best-vertex selection uses `np.argmax` over vertex
  objectives (first maximum wins, i.e. lowest asset index on ties).
- `_drift` zero-denominator guard returns the undrifted portfolio.
- The last `B_d` row(s) after the main loop are forward-filled from the
  last recorded decision row.

## 7. Costs

`gamma = 0.0002` (2 bps, module `GAMMA`, overridable per instance):
`turnover[d] = sum|b_next - b_open| / 2`, where `b_open` is the old
portfolio drifted to day d's open; `r_net = (1 + r_gross) * (1 - gamma *
turnover) - 1`. No turnover (and no cost) is charged during warmup.

## 8. Warmup, validity, panel contract, rebalance

- **Warmup:** first `WARMUP = 30` trading days held uniform (`1/n`); the
  state still observes/steps each warmup day.
- **Rebalance:** daily, **next-open**. For each day t+1: overnight return
  on the drifted old portfolio (`open_{t+1}/close_t`), trade at
  `open_{t+1}` to `b_next` (paying gamma on turnover), intraday return on
  the new weights (`close_{t+1}/open_{t+1}`). `B_d[t] = b_next` — the
  weights decided at close t.
- **Fill-aware X (Pattern-A; fixed Nov 17, 2026, #100 — same overlay as
  the OLPS siblings in db56378a):** `X_d[d] = 1 + R[d] / w_sum`, where
  `R[d]` is the exact honest net daily return (overnight × intraday − 1,
  net of gamma cost) and `w_sum = sum(B.shift(1)[d])`. `B_d` is always
  simplex (uniform warmup, simplex `b_next`), so `w_sum == 1` and the
  runner's `(B.shift(1) * (X-1))` recomputation reproduces `equity_net`
  to machine precision. `res.n_cash_mismatch_days` counts days that
  could not be encoded (zero prior weights with a non-zero honest
  return); it is a guard only and was 0 on every validated mode.
- **Result:** `mode`, `execution = "open"`, `daily_turnover`,
  `equity_net`, `tickers_used`, `n_cash_mismatch_days`; bcrp additionally
  sets `hindsight_benchmark = True`.

## 9. Reference results (for validation, not for fitting)

Runner trial Nov 17, 2026 (`FILE_FILTER=strategy_olps_ftl.py`,
`TAA_OFFLINE=1`, `TAA_FMP_FALLBACK=0`), window 2015-01-02 → 2026-10-09,
Nov 13 data vintage (`sp500_ohlcv.parquet` md5
`90521505a3740310f8a58a9b249bc629`, identical to the baseline run's copy).
"Before" is the Nov 16, 2026 full-library baseline
(`data/final_summary_report.csv`, close-to-close costless X — the wrong
basis); "After" is the same runner on the fill-aware X.

| Mode | CAGR before → after | Sharpe before → after | MaxDD before → after | Vol before → after |
|---|---|---|---|---|
| bcrp | 32.39% → 32.00% (−0.39pp) | 0.754 → 0.744 | −65.24% → −65.04% | 42.97% → 42.98% |
| ftl | 40.18% → 40.62% (+0.44pp) | 0.618 → 0.628 | −74.85% → −74.09% | 65.01% → 64.68% |
| ftrl | 26.23% → 21.85% (−4.38pp) | 0.446 → 0.388 | −71.11% → −69.62% | 58.79% → 56.29% |
| vrp_w60 | 30.50% → 21.03% (−9.47pp) | 0.313 → 0.218 | −85.22% → −84.66% | 97.44% → 96.29% |

Driver verification (Nov 17, 2026, direct `run()`): the runner formula
`(B.shift(1) * (X-1)).sum(axis=1)` reproduces `equity_net` with max
|daily-return deviation| 1.2e-16 (bcrp) and 4.4e-16 (vrp_w60);
`n_cash_mismatch_days = 0` on both. ftl/ftrl share the identical overlay
code path, and their runner CAGRs moved off the baseline by the amounts
above, confirming the encoding is live on all four modes.
Run completeness for the trial: 4/4 OLPSFTL modes OK, 0 omitted.

## 10. Known deviations from the papers

1. **Execution:** next-open vs the papers' close-to-close (Maulin's rule).
2. **Universe:** PIT S&P 500 ∩ complete-history tickers, not the papers'
   NYSE(O)/NYSE(N)/TSE/DJIA benchmark datasets.
3. **Solver:** the papers do not specify one; softmax parameterization +
   L-BFGS-B, warm-started, is ours (plus the D11 vertex guard, §4).
4. **Prefix cap:** ftl/ftrl solves use at most the last 756 trading days
   (~3y); the papers use the full observed prefix. BCRP's single solve is
   likewise capped at the last 756 days of the sample.
5. **Warmup:** 30 trading days uniform; the papers specify none.
6. **FTRL beta = 1.0** is our choice (survey Eq. 6/7 give the form, not
   the value); VRP's W = 60 is arbitrary.

## 11. Pseudocode

```
INPUT: self-loaded Open/Close panel (data/<index>_ohlcv.parquet)
U = PIT members at panel start ∩ complete Open+Close history tickers
X[:, d] = close_{d+1} / close_d                      # relatives
state = _BCRPState(n, X) if bcrp else _FTLState(n, beta, window)
hold uniform for first 30 days; state.step(X) each day
for t from 30 to T-2:
    b_next = state.b                                 # decided from data <= close t
    overnight = b_hat . (open_{t+1}/close_t)         # old (drifted) portfolio
    b_open    = drift(b_hat, open relatives)
    turnover  = sum|b_next - b_open| / 2
    intraday  = b_next . (close_{t+1}/open_{t+1})    # new weights
    b_hat     = drift(b_next, intraday relatives)
    state.step(X[:, t])                              # observe day t+1 after it closes
    B_d[t] = b_next
r_gross(d) = overnight(d) * intraday(d) - 1
r_net(d)   = (1 + r_gross(d)) * (1 - gamma * turnover(d)) - 1
X_d[d]     = 1 + r_net(d) / sum(B_d[d-1])            # fill-aware X (Pattern-A)
```

## 12. Notes / ambiguity flags

- ⚠️ **BCRP is a hindsight benchmark, never a strategy.** Its weights are
  solved on the full sample (including the future); the engine still
  applies next-open execution and costs to those weights, but the numbers
  must never be compared 1:1 with the online modes.
- ⚠️ **Hard-coded hyperparameters not in MODE_PARAMS (follow the code):**
  `GAMMA = 0.0002`, `WARMUP = 30`, `OPT_CAP = 756` are module constants;
  the solver's `maxiter=200 / ftol=1e-9` (500 for BCRP's single solve)
  are literals in `_log_optimal` / `_BCRPState`. Modes vary only `algo`,
  `beta`, and `window`.
- **Runner warning (pre-existing, observed Nov 17, 2026):** the runner
  logs "strategy_olps_ftl.OLPSFTL has no MODES declaration; inferring 4
  modes from the registry" — modes are discovered from `MODE_REGISTRY`;
  results are unaffected.
- **Validation pointer:** the docstring cites
  `research/olps_ftl_20261012.csv` as the strategy-specific validation
  file; it does not exist yet (the paper-map rows likewise say
  "pending"). The authoritative current figures are the full-library
  run's `final_summary_report.csv` and §9 above.
- **Cost of ftl:** the daily re-solve on a growing prefix makes `ftl`
  the slowest mode in this file.
- Module `__main__` block: construction smoke tests for every registry
  mode, a synthetic-data FTL validity test, and the D11 vertex-guard
  regression test (both beta = 0 and beta = 1).
