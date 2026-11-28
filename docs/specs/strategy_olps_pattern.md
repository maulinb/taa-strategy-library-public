# Implementation Spec — Györfi Pattern-Matching OLPS (B^H / B^K / B^NN / semi-log / Markowitz-type / GV-type)

**File:** `strategy_olps_pattern.py` (class `OLPSPattern`)
**Source:** six Györfi-family variants, all labeled RECONSTRUCTION FROM SURVEY
FORMULAS/DESCRIPTION (Li & Hoi, arXiv:1212.2129, Sec. 3.4):
- Györfi, Lugosi, Udina, "Nonparametric kernel-based sequential investment strategies," *Mathematical Finance* 16(2), 2006 (B^K; histogram variant B^H).
- Györfi, Lugosi, Udina, "Nonparametric nearest neighbor based empirical portfolio selection strategies," 2008 (B^NN).
- Györfi et al., "Semi-log-optimal" (2007).
- Ottucsák & Vajda, "Nonparametric kernel-based Markowitz-type" (2007).
- Györfi & Vajda, "Nonparametric kernel-based GV-type" (2008).

**Replication status:** reconstruction (labeled, not verified against paper numbers).
**Spec scope:** all 12 modes in `MODE_REGISTRY`.

## 1. Modes

| Mode | Algorithm | Objective on selected sample | Window w (days) |
|---|---|---|---|
| `bh_w5` / `bh_w10` | B^H (histogram cells) | log-optimal | 5 / 10 |
| `bk_w5` / `bk_w10` | B^K (Gaussian kernel) | log-optimal | 5 / 10 |
| `bnn_w5` / `bnn_w10` | B^NN (nearest neighbor) | log-optimal | 5 / 10 |
| `bsemi_w5` / `bsemi_w10` | kernel-selected | semi-log (2nd-order Taylor of log) | 5 / 10 |
| `bmark_w5` / `bmark_w10` | kernel-selected | Markowitz-type: mean − 0.5·var | 5 / 10 |
| `bgv_w5` / `bgv_w10` | kernel-selected | GV-type: power utility γ=0.5 | 5 / 10 |

The mode selects only `algo` and `w`; kernel bandwidth `h=0.1` and histogram
bins `n_bins=3` are hard-coded in `_PatternState.__init__` (see §12 flag).

## 2. Universe (exact tickers and roles)

Ticker role (per-algorithm, declared in `MODE_REGISTRY`): `"universe": "sp500"`.
At run time: PIT S&P 500 members as of the panel's first date, intersected
with complete Open/Close history tickers in `data/sp500_ohlcv.parquet`.
Requires ≥2 tickers. Static (fixed at panel start).

⚠️ **Discovery override:** `OLPSPattern.required_tickers()` returns `["SPY"]`
— the module docstring-free comment explains the source scan finds only junk
strings (e.g. "RELP", "LA") that are all-NaN in the shared panel, so without
this the runner's PIT SPY injection never fires ("insufficient data (0
tickers)"). `DATA_SOURCES` declares `yahoo: ["SPY"]`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily Open and Close from `data/<index>_ohlcv.parquet`, loaded
  via `data.ensure_cache.ensure_cache` (the only OLPS file in this batch to
  use `ensure_cache` for the OHLCV load).
- **Similarity search is strictly historical:** each day the search uses the
  window ending *today* but only retrieves matches whose *next-day* relatives
  are already observed; today's portfolio was chosen from history strictly
  before today. Comment in code: "The portfolio for tomorrow is chosen from
  history strictly before today — no lookahead."

## 4. Signal computation (per day t)

Shared `_PatternState` engine (window `w`, algorithm `algo`):

1. **Window archive:** maintains the list of past flattened `w`-day relative
   windows (`(T_hist, w·n)` array, preallocated/grown to avoid O(T²) copying)
   plus each window's *next-day* relatives.
2. **Selection** (`_select`, needs ≥10 archived windows, else returns None → hold):
   - `bh`: histogram cells via per-coordinate tercile bins (n_bins=3) over the
     window history; exact cell match; requires ≥5 matches.
   - `bk`/`bsemi`/`bmark`/`bgv`: Gaussian kernel `K = exp(−d²/(2h²))`,
     `h = 0.1`, on per-coordinate-standardized Euclidean distances; keeps the
     top-95%-mass contributors (minimum 10).
   - `bnn`: `ell = max(10, sqrt(T_hist))` nearest neighbors by Euclidean
     distance, uniform weights.
3. **Objective solve** (`_solve_sample`, softmax parameterization + L-BFGS-B
   warm-started from the previous portfolio, maxiter=150):
   - `log`: maximize Σ wts·log(b·x).
   - `semilog`: maximize Σ wts·[(u−1) − (u−1)²/2], u = b·x.
   - `markowitz`: maximize mean − 0.5·var of portfolio relatives on the sample.
   - `gv`: maximize Σ wts·2(√(b·x) − 1) (CRRA γ=0.5).
   On optimizer failure: fall back to `1/n` (prints a warning).
4. **Empty similarity set → hold previous portfolio** (as the papers do).

## 5. Portfolio construction

The solver's output is projected onto the simplex — **long-only, fully
invested**. When no valid selection exists, the previous day's portfolio is held.

## 6. Tie-breaking and comparison-edge summary

- `bh` cell binning uses strict `>` against tercile cut points.
- B^NN distance ties order by `argsort` (index order = chronological).
- `bk` top-mass cut: ties in kernel weight at the 95% boundary resolved by
  `argsort` order.

## 7. Costs

`gamma = 0.0002` (2 bps): `r_net = (1 + r_gross)·(1 − gamma·turnover) − 1`,
`turnover = Σ|b_next − b_open| / 2`.

## 8. Warmup, validity, panel contract, rebalance

- **Warmup:** first `WARMUP = 60` trading days held uniform (similarity search
  needs history); the state still steps/observes during warmup.
- **Rebalance:** daily, **next-open**: `b_{t+1}` from close-`t` data; overnight
  on old weights; trade at `open_{t+1}`; intraday on new weights.
- **Panel contract (Oct 18, 2026):** `PIT_MANAGED_UNIVERSE = True`; the strategy
  **self-loads** via `ensure_cache`. No `Algo.prepare_panel` override; the
  runner's default panel contract is effectively moot (minimal frame supplied).
- Result: `mode`, `execution = "open"`, `daily_turnover`, `equity_net`,
  `tickers_used`.

## 9. Reference results (for validation, not for fitting)

No own CAGR/Sharpe/MaxDD figures are recorded in the module docstring —
**not recorded in docstring — re-run before quoting**. Results CSV:
`research/olps_pattern_20261012.csv` (per the docstring; verify it exists
before citing).

## 10. Known deviations from the papers

1. **Execution:** next-open vs papers' close-to-close.
2. **Universe:** PIT S&P 500 ∩ complete-history tickers, not the papers' datasets.
3. **Sub-solver:** log-optimal sub-solves use softmax parameterization +
   L-BFGS-B warm-started (shared helper, same as `strategy_olps_ftl.py`).
4. **B^H:** histogram cells via per-asset quantile bins (n_bins=3); the papers'
   exact discretization is not reproduced.
5. **B^K:** single expert over `w` per mode (the papers ensemble over (w,h));
   bandwidth `h=0.1` per survey guidance.
6. **Objectives:** semi-log / Markowitz-type (λ=1) / GV-type (γ=0.5) per survey
   description; the latter three objective variants are RECONSTRUCTION FROM
   SURVEY DESCRIPTION.
7. **Warmup:** 60 days uniform; papers specify none.

## 11. Pseudocode

```
INPUT: self-loaded Open/Close panel via ensure_cache (data/<index>_ohlcv.parquet)
U = PIT sp500 members at panel start ∩ complete-history tickers
state = _PatternState(n, w, algo, h=0.1, n_bins=3)
hold uniform for first 60 days; state.step(X) each day to build the archive
for each day t from 60 to T-2:
    X_sel, wts = state._select()          # None if <10 windows or <5 matches
    if available: b_next = _solve_sample(X_sel, wts, objective) else: hold
    overnight = open_{t+1}/close_t; trade at open with gamma cost
    intraday  = close_{t+1}/open_{t+1}; hold b_next
    state.step(X[t])                       # archive window ending today for tomorrow
r_net(d) = (overnight*intraday - 1) with (1 - gamma*turnover) drag
```

## 12. Notes / ambiguity flags

- ⚠️ **Hard-coded hyperparameters not in MODE_PARAMS (follow the code):**
  `h=0.1` and `n_bins=3` are `_PatternState` constructor defaults; modes vary
  only `algo` and `w`. A builder reading only `MODE_REGISTRY` would miss them.
- `_solve_sample`'s markowitz branch contains a dead no-op line
  (`np.dot(wts, (Bx - mean) ** 2)` whose value is discarded) before the real
  computation — behavior-neutral; leave as-is.
- The pattern-matching search over ~400 stocks × thousands of days is the
  most expensive daily computation in the OLPS library (docstring).
- Module `__main__` block: construction smoke tests + synthetic `_PatternState`
  tests for all six variants.
