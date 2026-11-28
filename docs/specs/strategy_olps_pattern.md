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

The mode selects only `algo` and `w`; kernel bandwidth defaults to
`h = sqrt(w·n)` (dimension-scaled, issue #36, Nov 14 2026 — the old
fixed `h=0.1` underflowed to all-zero weights) and histogram bins
`n_bins=3` are hard-coded in `_PatternState.__init__` (see §12 flag).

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
     `h = sqrt(w·n)` (dimension-scaled, #36), on
     per-coordinate-standardized Euclidean distances; keeps the
     top-95%-mass contributors (minimum 10). If the kernel weights sum
     to zero or are non-finite, `_select` returns None (NaN guard, #36)
     and the previous portfolio is held.
   - `bnn`: `ell = max(10, sqrt(T_hist))` nearest neighbors by Euclidean
     distance, uniform weights.
   - **Refresh cadence (issue #20 Decision 4 option (b), Nov 14 2026):**
     the bh quantile bins and the std scaler are cached and refreshed
     every 10 decision days (`REFRESH_EVERY = 10`) instead of daily.
     Backtest numbers bit-identical to the daily-refresh version
     (Nov 14 2026 runner trial, all 12 modes, 2015-01-02 →
     2026-10-09); bh_w5 401s → 105s, bh_w10 870s → 171s on the
     2015-2019 window.
3. **Objective solve** (`_solve_sample`, softmax parameterization + L-BFGS-B
   warm-started from the previous portfolio, maxiter=150):
   - `log`: maximize Σ wts·log(b·x).
   - `semilog`: maximize Σ wts·[(u−1) − (u−1)²/2], u = b·x.
   - `markowitz`: maximize mean − 0.5·var of portfolio relatives on the sample.
   - `gv`: maximize Σ wts·2(√(b·x) − 1) (CRRA γ=0.5).
   On optimizer failure: fall back to `1/n` (prints a warning).
   - **D11 vertex guard (Nov 2026, audit finding D11):** after the warm
     solve, the result is compared against the best of {warm start,
     uniform, every single-asset vertex}; if a candidate beats it, the
     solver re-solves from the softened best candidate and from uniform
     (L-BFGS-B `gtol=1e-12`, maxiter=300) and returns the best portfolio
     by objective — so the returned portfolio is never worse than the
     best single stock on the sample. On days the warm solve is already
     best, the result is bit-identical to the pre-fix solve.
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

Nov 14 2026 runner trial (post-refresh code, K=10), window
2015-01-02 → 2026-10-09 — bit-identical to the Nov 11 2026 pre-fix
run on every mode (CAGR/MaxDD/Sharpe/Vol diff 0.0; equity curves
bit-identical on all 2,961 dates):

| Modes | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| bh_w5, bh_w10 | 10.40% | 0.56 | −40.89% |
| bk/bnn/bsemi/bmark/bgv w5 | 23.53% | 0.56 | −75.94% |
| bk/bnn/bsemi/bmark/bgv w10 | 23.53% | 0.56 | −75.94% |

(The five w5 kernel-family modes agree to ~1e-7; same for w10 —
see §12: only 3 distinct result vectors across the 12 modes.)
Exact per-mode values are in the run CSV. Results CSV:
`research/olps_pattern_20261012.csv` (per the docstring; verify it
exists before citing).

Runner after the Nov 14 #100 fill-aware-X fix (Nov 11 data vintage;
driver-verified to reproduce the honest next-open equity_net to machine
precision on bh_w5, bk_w5, bk_w10; the other nine modes share the same
overlay code path and the same three result vectors):

- `bh_w5` / `bh_w10`: **10.51% CAGR / 0.57 Sharpe / −40.81% MaxDD**
  (frozen equal-weight — 0 matches ever; before: 10.40% / 0.56 / −40.89%).
- `bk_w5` / `bk_w10` / `bnn_w5` / `bnn_w10` / `bsemi_w5` / `bsemi_w10` /
  `bmark_w5` / `bmark_w10` / `bgv_w5` / `bgv_w10`: **23.50% CAGR /
  0.56 Sharpe / −75.94% MaxDD** (single-stock NFLX vertex; before:
  23.53% / 0.56 / −75.94%).

Combined re-validation (Nov 15 2026, branch `fecdfc73`): #36
dimension-scaled bandwidth + #100 fill-aware X + D11 vertex guard,
12/12 modes, window 2015-01-02 → 2026-10-09, Nov 10 panels
(`sp500_ohlcv.parquet` md5-verified unchanged vs the Nov 14 trial;
the runner stamps `data_as_of` 2026-11-13 from its global price
panel, which these strategies do not read). First run with a working
kernel + un-stuck solver + honest X at once.

| Modes | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| bh_w5, bh_w10 | 10.51% | 0.57 | −40.81% |
| bk_w5 | 40.08% | 0.85 | −67.49% |
| bk_w10 | 35.37% | 0.76 | −61.65% |
| bnn_w5 | 1.46% | 0.03 | −85.52% |
| bnn_w10 | −6.83% | −0.13 | −82.15% |
| bsemi_w5 | 39.48% | 0.84 | −66.47% |
| bsemi_w10 | 35.57% | 0.77 | −62.62% |
| bmark_w5 | 38.86% | 0.83 | −64.74% |
| bmark_w10 | 36.04% | 0.78 | −62.09% |
| bgv_w5 | 34.04% | 0.68 | −71.21% |
| bgv_w10 | 31.83% | 0.65 | −70.36% |

Pandas-3 reference (Nov 18 2026): `bmark_w5` is now 38.86% / 0.83 /
−64.74% (was 39.70% / 0.85 / −64.00% under pandas 2): scipy-stack
L-BFGS-B termination difference on a near-tie markowitz objective
(first flip 2016-03-31, NFLX vertex vs 0.98/0.02 mix, objective gap
2.1e-07); no code bug, no code change. Expect ~38.86% in the
post-merge re-run, not 39.70%.

`bmark_w10` control walk (Nov 19 2026): 36.04% / 0.78 / −62.09%
(was 36.01% / 0.78 / −62.20% under pandas 2). Different proximate
mechanism from `bmark_w5`: the solvers agree on identical inputs
(2x2 cross-solve reproduces the other stack's answer to ~1e-10 on
both flip days), so this is warm-start chaining of accumulated 1-ULP
stack noise, amplified at a near-tie markowitz solve (first material
flip 2022-03-15, AMD/NVDA/GME mix, objective gap 1.2e-09; max weight
diff 0.017 on 2022-03-21; no vertex flip, no argmax change; selection
identical). No code bug, no code change. Expect ~36.04% in the
post-merge re-run, not 36.01%.

Decomposition vs the D11-only trial: all 12 pattern modes move. bh
moves only +0.10pp, matching #136's validated 10.51% exactly
(fill-aware X alone); the other ten move +0.89pp to +27.52pp, except
bnn_w5/bnn_w10 and bgv_w5, which move down. The non-pattern files
(ktpt_scrp, ftl) reproduce bit-identically. #135 alone moved
≤3.5e-7 CAGR and #136 alone left the family collapsed at the 23.50%
NFLX vertex, so the moves are the interaction of the three fixes, not
any one of them. The bnn modes move DOWN (6.93% → 1.46%, −2.88% →
−6.83%) — the combined fix does not uniformly flatter results.
Skeptical read: CAGRs of 31–40% with Sharpe 0.65–0.85 and MaxDDs
−62%…−86% are extreme for a daily 2015–2026 PIT S&P 500 backtest;
no independent baseline exists for the all-three-fixed configuration.
Provisional until the full-library rerun; the family deserves a
dedicated audit (selection-k, weight-spread, vertex-concentration)
before these figures are treated as the library's.

KERNEL WARNING (applies to the 23.50%/23.53% rows above, NOT to the
combined trial): these CAGRs are NOT meaningful until #20 is decided — the
kernel is mathematically broken (wts.sum()==0 on 386/386 days; see the
docstring). Do NOT cite them as validated strategy returns.

## 10. Known deviations from the papers

1. **Execution:** next-open vs papers' close-to-close.
2. **Universe:** PIT S&P 500 ∩ complete-history tickers, not the papers' datasets.
3. **Sub-solver:** log-optimal sub-solves use softmax parameterization +
   L-BFGS-B warm-started (shared helper, same as `strategy_olps_ftl.py`),
   with the D11 vertex guard (Nov 2026): after the warm solve the result
   is compared against the best of {warm start, uniform, every
   single-asset vertex} and re-solved from the softened best candidate /
   uniform if a candidate beats it, so the returned portfolio is never
   worse than the best single stock on the sample.
4. **B^H:** histogram cells via per-asset quantile bins (n_bins=3); the papers'
   exact discretization is not reproduced.
5. **B^K:** single expert over `w` per mode (the papers ensemble over (w,h));
   bandwidth `h = sqrt(w·n)` (dimension-scaled, #36, Nov 14 2026).
   Prior limitation (kept on record): fixed `h=0.1` underflowed on
   w·n ~ 2000–4000-dim standardized distances (`wts.sum()==0` on
   386/386 sampled days), so `bk` was really log-optimal on the last 10
   history rows landing on a 100% single-stock vertex — only 3 distinct
   result vectors across 12 modes in the Nov 11 2026 run.
6. **Objectives:** semi-log / Markowitz-type (λ=1) / GV-type (γ=0.5) per survey
   description; the latter three objective variants are RECONSTRUCTION FROM
   SURVEY DESCRIPTION.
7. **Warmup:** 60 days uniform; papers specify none.

## 11. Pseudocode

```
INPUT: self-loaded Open/Close panel via ensure_cache (data/<index>_ohlcv.parquet)
U = PIT sp500 members at panel start ∩ complete-history tickers
state = _PatternState(n, w, algo, h=None, n_bins=3)  # h=None -> sqrt(w*n), #36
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
  `h=None → sqrt(w·n)` (dimension-scaled default, #36) and `n_bins=3`
  are `_PatternState` constructor defaults; modes vary only `algo` and
  `w`. A builder reading only `MODE_REGISTRY` would miss them. An
  explicit `h` is still accepted (experiments only).
- ⚠️ **KNOWN LIMITATION — kernel degenerate (measured Nov 14 2026,
  issue #20 evidence):** with h=0.1 on standardized distances of
  dimension w·n (~2000–4000), the median squared distance is ~3303,
  so exp(−d²/(2h²)) underflows to exactly 0 and wts.sum()==0 on every
  bk-family day (386/386 decision days measured). The kernel weights
  nothing: argsort of an all-zero array returns the last 10 history
  rows, and the log-optimal solve lands on a 100% single-stock vertex
  (NFLX on all sampled days). Only 3 distinct result vectors exist
  across the 12 modes. B^H never matches (0 matches on every day
  measured) and holds uniform forever. The bandwidth fix (h scaled to
  dimension, h = sqrt(w·n)) and the NaN guard are applied in #36
  (Nov 14 2026). Evidence:
  `~/workspace/goals/dev-team-inspection-feedback-fixes/hidden_files/olps_pattern_options_2026-11-14.md`.
- `_solve_sample`'s markowitz branch used to contain a dead no-op line
  (`np.dot(wts, (Bx - mean) ** 2)` whose value was discarded) before the real
  computation — removed in the D11 refactor (Nov 2026); behavior-neutral.
- The pattern-matching search over ~400 stocks × thousands of days is the
  most expensive daily computation in the OLPS library (docstring).
- Module `__main__` block: construction smoke tests + synthetic `_PatternState`
  tests for all six variants.
