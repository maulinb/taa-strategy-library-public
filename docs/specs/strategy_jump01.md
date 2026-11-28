# Implementation Spec — Jump-Model 0/1 Regime Timing

**File:** `strategy_jump01.py` (class `Jump01`)
**Source:** "Downside Risk Reduction Using Regime-Switching Signals,"
arXiv 2402.05272v2 (2024).
**Replication status:** RECONSTRUCTION FROM THE TASK SPEC. The paper's
PDF could not be fetched independently at build time (transport timeout
on arxiv.org), so the rules come from the supplied spec and have NOT
been checked against the PDF's exact numbers, window definitions, or
parameter values. Re-verify against the PDF before claiming a faithful
replication. The file's honest verdict is a **documented partial
negative** (drawdown reduction replicates; outperformance does not).
**Spec scope:** the two registry modes of `JUMP01_MODE_REGISTRY`.

## 1. Modes

| Mode | `frequency` | Rule |
|---|---|---|
| `jump01_daily` | daily | Daily causal 2-state jump-model bear state on SPY; bear → 100% T-bills, bull → 100% SPY |
| `jump01_monthly` | monthly | Same daily jump-model state, sampled at month-end closes and forward-filled between month-ends |

Both modes share the identical daily bear-state series; they differ
only in decision sampling.

## 2. Universe (exact tickers and roles)

Per-mode ticker roles (identical for both modes):

| Role | Ticker |
|---|---|
| `equity` | SPY |
| `cash` | BIL |
| `cash_fallback` | SHY (PIT-correct T-bill proxy before BIL's 2007-05-30 inception) |

`required_tickers()` returns all three so the runner includes them in
the price frame (Gate 4 consistency). The bear-state series itself is
computed from SPY log returns only.

## 3. Data inputs and point-in-time timing

- **Prices:** daily SPY closes (total-return). BIL/SHY closes for the
  cash leg.
- **Regime states:** `data/jump01_bear_spy.parquet` — daily causal
  bear-state series + fitted centroids, shared by both modes. Computed
  incrementally by `_online_jump_bear` and cached; missing dates are
  filled in on demand (deterministic: fixed seed, farthest-point
  restarts, no warm-start chain — cached and fresh runs agree
  exactly).
- **Jump model (the paper's method, not a proxy):** coordinate-descent
  fit of a 2-state jump model (`regime_models.fit_jump_model`) on the
  trailing **252 trading days** (`FIT_WINDOW`), jump penalty
  **lam = 100** (squared-percent units on returns×100), centroids
  **refit every 5 trading days** (`REFIT_EVERY`; the daily state still
  uses data through t). The online state is the DP endpoint
  (`regime_models.jump_online_state`) — uses only data through day t
  (causal). **Bear = the state with the lower centroid (drift).**
  lam sensitivity on the final window (gross CAGR / switches):
  lam=25 → 7.71%/99, 50 → 7.85%/79, 100 → 7.58%/67, 200 → 6.91%/61,
  400 → 6.91%/61 — the verdict does not depend on lam; lam=100 is the
  middle of the range, chosen for regime persistence, not fitted.
- **First causal signal:** index 252 of the price series → 1994-01-27
  on the standalone path (verified: bear cache starts 1994-01-27,
  bear 36.1% of days — matches the docstring's "36%").
- **Costs:** the strategy code is cost-agnostic like the rest of the
  library; the paper's **10bps** costs on turnover are applied in
  `main()`'s validation only (reported net numbers).

## 4. Signal computation (per trading day t)

1. Causal bear state b(t) ∈ {0,1} from the online jump model (daily
   mode), or the month-end-sampled bear state forward-filled
   (monthly mode: `bear_f` sampled at last-trading-day month-ends).
2. **Decision-day weights W(t)** (decided at close t):
   - bull (b=0) → 100% SPY;
   - bear (b=1) and BIL valid → 100% BIL;
   - bear and BIL NaN → 100% SHY (pre-BIL-inception fallback);
   - pre-SHY (pre-2002) bear days: weight goes to the SHY column and
     earns 0% via the `fillna(1.0)` gross-return convention (same as
     bulla_ms) — conservative, since T-bills yielded ~4% then.
3. No weights before the first causal signal (no zero-filling).

## 5. Portfolio construction

- 0/1 (all-or-nothing): 100% SPY or 100% risk-free. No partial
  positions, no leverage.
- **2-day execution delay** (the paper's rule: signal at close t
  executes at open t+2). Encoding: the runner computes
  `return_d = B[d−1] · r[d]` with B rows as decision dates, so the
  strategy stores **B = W.shift(1)**: B[d−1] = W[d−2], i.e. the signal
  at t₀ is held on day d = t₀+2. Verified by an explicit switch-date
  check in `main()`: every held-weight change lands exactly 2 trading
  days after its decision change (`delay_ok`).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Bear definition | Lower-centroid state of the 2-state fit (not a return threshold) |
| Monthly sampling | Last trading day of month; forward-filled until next month-end |
| BIL missing | → SHY column (PIT-correct); pre-SHY → 0% via fillna(1.0) |
| Missing regime state | Day skipped (loop `continue`s on non-finite windows) |

## 7. Warmup, validity, and start of track record

- 252 trading days of SPY history before the first causal bear state
  (the jump-model fit window). Track record starts at the first signal
  date (1994-01-27 standalone; see §8 for the runner path).

## 8. Panel contract

**DEFAULT trim — with a material consequence the reviewer must note.**
`Jump01` does NOT override `Algo.prepare_panel` and its `run()` does
not strip. The runner trims the per-mode panel `[SPY, BIL, SHY]` to
the common valid period (`dropna(how="any")`), which binds on **BIL
(2007-05-30)**. Under the runner, therefore, the backtest starts
2007-05-30 — the SHY-fallback and pre-2002 0%-cash PIT logic in §4
never fires, and the 1994–2007 history the reference figures rest on
is absent. The standalone path (`run_daily_direct()` on untrimmed
`_load_prices()`) is the only path that exercises the full logic.
**Options for the reviewer:** (a) accept the 2007+ runner window and
re-record reference figures for it; (b) give Jump01 a panel-contract
override (full untrimmed panel, strategy-side warmup) since its cash
ladder is explicitly PIT-designed. Do NOT quote the §11 figures as
runner results.

## 9. Rebalance schedule and execution timing

- **Daily mode:** position re-evaluated every trading day; changes
  only on regime switches (67 switches over 1994–2026 at lam=100).
- **Monthly mode:** decisions sampled at month-end, held all month.
- **Execution:** 2-day delay as encoded in §5 (B = W.shift(1) under
  Convention A). No lookahead: the DP state at t uses only data
  through t.

## 10. Worked example

Daily mode. The online jump model labels 2008-09-19 as bear (lower
centroid). W(2008-09-19) = 100% BIL. B = W.shift(1) → B(2008-09-22)
= 100% BIL; the runner's shift holds it from 2008-09-23 (t+2 trading
days after the signal — the paper's "executes at open t+2").
Monthly mode: the Sep-2008 month-end bear reading would instead take
effect with the October signal.

## 11. Reference results (for validation, not for fitting)

From the file docstring — **standalone untrimmed path only**
(`_load_prices()`, 1994-01-27 → 2026-10-13). Gross of costs unless
noted:

- `jump01_daily` (lam=100): **7.58% CAGR / 0.51 Sharpe / −45.76%
  MaxDD** gross (7.13% net of 10bps; net MaxDD −48.10%); bear 36% of
  days; 67 switches.
- SPY buy-and-hold, same window: 10.85% / 0.58 / −55.19%.
- Paper-like 1994–2023 cut: 7.94% vs SPY 10.00% (lam=100).

**Honest verdict (in-file):** the strategy does NOT beat buy-and-hold
on returns, but DOES deliver milder drawdowns — half of the paper's
claim vindicates; the "beats buy-and-hold" half does not replicate on
1994–2026. Worst episode: peak 2000-09-01 → trough 2008-10-10,
−45.76%, recovered 2013-07-18 (~13 years underwater). Strategy-specific
validation: `data/jump01_validation.csv`. **STALE-if-quoted-as-runner:**
these figures predate any runner-path run and the runner's default
trim (§8) — re-run before quoting.

## 12. Known deviations from the paper / write-up

1. **SPY (1993+)** as the equity leg instead of the S&P 500 index →
   sample 1994–2026 vs the paper's 1990–2023.
2. **lam=100, 252-day window, 5-day refit cadence** are our choices
   (paper's values unverified — PDF not fetched at build time).
3. **Cash ladder BIL → SHY → 0%** (PIT-correct pre-inception
   handling).
4. **Costs in validation only**, not baked into weights.
5. `jump01_monthly` is our own convenience variant (the paper uses
   daily signals).
6. A 2-state Gaussian HMM alternative was tried and REJECTED (1204
   switches, 5.80%/0.49/−46.51% gross, 2.74% net) — the jump penalty
   is what makes regimes persistent.

## 13. Pseudocode

```
INPUT: daily SPY closes (full history) + BIL/SHY closes; bear cache jump01_bear_spy.parquet
for each trading day t (starting at index 252):
    X = log returns over [t-251, t] * 100
    if t is a refit day (every 5): centroids = fit_jump_model(X, lam=100, 2 states, seed=0)
    s(t) = jump_online_state(X, centroids)          # causal DP endpoint, data through t only
    bear(t) = (s(t) == argmin(centroids))
# decision-day weights (close t):
if monthly: b(t) = bear(last trading day of t's month), ffilled
W(t) = 100% SPY                       if not b(t)
W(t) = 100% BIL                       if b(t) and BIL valid
W(t) = 100% SHY                       if b(t) and BIL NaN      # pre-2007-05-30
       (pre-2002: SHY column earns 0% via fillna(1.0))
B = W.shift(1)     # Convention A; runner's shift realizes the paper's t+2 execution
track record starts at first causal signal (index 252)
```
