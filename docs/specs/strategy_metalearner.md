# Implementation Spec — Meta-Learners over TAA Library Strategies (MetaLearner)

**File:** `strategy_metalearner.py` (class `MetaLearner`)
**Source:** Helmbold et al. (1998), "On-line Portfolio Selection" (Hedge/EG);
Herbster & Warmuth (1998), "Tracking the Best Expert" (Fixed-Share);
Zhu et al. (2019), arXiv:1911.05309 (Thompson Sampling bandit).
**Replication status:** labeled reconstruction — the Hedge update
`w_i *= exp(η · r_i / |r_p|)` (with the `|·|` and `clip(±2)` guards) is a
**non-standard variant** of Helmbold et al. (1998), disclosed in the docstring's
PAPER-UNIQUE ITEMS; and the "experts" are ETF proxies with hard-coded rules,
not live library strategies.
**Spec scope:** the four modes of `MODE_PARAMS` on the single `MetaLearner`
class. `main()` is a yfinance scratch validator (uses an SPY/AGG blend for AOR
when AOR is missing — NOT the runner path).

## 1. Modes

| Mode | Update rule | η | Extra |
|---|---|---|---|
| `meta_hedge` | Hedge / Exponential Gradient | 0.5 | — |
| `meta_hedge_aggr` | Hedge / Exponential Gradient (aggressive) | 2.0 | — |
| `meta_fixedshare` | Hedge + fixed-share redistribution | 0.5 | α = 0.01 |
| `meta_thompson` | Thompson Sampling bandit | n/a | Beta(1,1) priors; softmax temp 5 |

## 2. Universe (exact tickers and roles)

**No per-mode `tickers` dict exists** in `MODE_PARAMS` (only `algo`/`eta`/`alpha`
params). The ticker mapping is fixed module-wide via `EXPERT_ETFS`:

| Expert (role) | ETF (ticker) |
|---|---|
| `trend` (trend-following proxy) | SPY |
| `defensive` (defensive proxy) | TLT |
| `balanced` (balanced proxy) | AOR |
| `gold` (alternative proxy) | GLD |
| `cash` (cash proxy) | BIL |

`self.tickers = list(EXPERT_ETFS.values())` = `[SPY, TLT, AOR, GLD, BIL]`;
`investable`/`all_assets` = the same list. Initial expert weights are uniform
(1/5 each) but the first month's uniform weights are **dropped** (no prior
month-end to attach them to — flat first month, §5).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for the 5 ETFs (runner panel; `main()`
  downloads 2005-01-01 onward from yfinance).
- **Expert returns:** daily closes → month-end closes on **last trading day of
  each month** (remapped from calendar month-ends so signal dates are real
  trading days) → monthly expert returns `expert_rets` = pct_change, NaN-dropped.
  All inputs are strictly ≤ the decision month.
- Each expert is a single ETF proxy with a trivial rule (hold the ETF); the
  "strategy returns" are just the ETF's monthly total returns.

## 4. Signal computation (per month-end t)

Let `r_i(t)` = expert i's return in month t, `r_p(t) = Σ w_i(t)·r_i(t)`.

- **hedge / fixedshare:** relative performance
  `rel_i = r_i / (|r_p| + 1e-12)`, clipped to `[−2, +2]`; if `|r_p| < 1e-12`,
  `rel = 0`. Update: `w_i ∝ w_i · exp(η · rel_i)`, renormalized to sum 1.
- **fixedshare:** after the Hedge update, mix: `w = (1−α)·w_hedge + α/5`
  (α = 0.01) — the uniform floor lets the algorithm switch to a newly-best
  expert.
- **thompson:** sample `θ_i ~ Beta(α_i, β_i)`; weights =
  softmax(`θ·5`) = `exp(θ·5)/Σ`. Posteriors updated when `t ≥ 6`: compute each
  expert's Sharpe over the trailing 6 months (`mean/(std+1e-12)`); experts at or
  above the median Sharpe get `α_i += 1` ("success"), below-median get
  `β_i += 1`. Note: Thompson draws come from a **seeded** local
  `np.random.RandomState(42)` (Nov 2026; same convention as
  `strategy_libmeta.py`) — the mode is now deterministic and the figures
  below are the seeded reference. Previously unseeded `np.random.beta`
  (the docstring's old "(seeded; unseeded runs vary)" claim was false
  for the runner path — corrected Nov 18, 2026).

Weights for month t (recorded as `weights_hist[t]`) earn month t's return in
the loop, then are shifted for execution (see §5).

## 5. Position sizing and rebalancing

- Monthly rebalance among the 5 ETFs; weights always sum to 1 (Hedge
  renormalization; Thompson softmax).
- **Weight placement (fixed Oct 10, 2026):** `weights_hist[t]` (weights that
  earned month t in the loop) is placed at the **end of month t−1** and
  forward-filled from there — i.e., B is decision-aligned per Convention A so
  the runner's `B.shift(1)` starts earning from month t's first trading day.
  The pre-fix version placed `w_t` at month t's end, holding 1-month-stale
  weights (2 months on weekend month-ends) — superseded.
- First month (uniform burn-in) is dropped: it has no prior month-end to attach
  to, so the track record starts flat.
- Daily: monthly weights forward-filled to daily (no intra-month trading).

## 6. Costs

No explicit transaction-cost model. Weights are re-set monthly across the 5
ETFs; the update is smooth (multiplicative), but no cost is deducted.

## 7. Panel contract

Does NOT override `Algo.prepare_panel` → **default contract applies**: the
runner trims to the common valid period over the 5 ETFs (`dropna(how="any")`)
before `run_daily_direct`. AOR's history (inception Nov 2008) therefore pushes
the live start into early 2009, matching the docstring's "2009→2026" window.
Inside `run_daily_direct`, `prices_daily[self.tickers].dropna(how="all")` is
applied again defensively.

## 8. Reference results (for validation, not for fitting)

Post-fix (Oct 10, 2026; 1-month-stale weight placement fixed; runner
B.shift(1) convention; 2009 → 2026-10-12):

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `meta_hedge` | 13.92% | 0.83 | −33.72% |
| `meta_hedge_aggr` | 14.32% | 0.84 | −33.72% |
| `meta_fixedshare` | 12.47% | 0.82 | −28.53% |
| `meta_thompson` | 8.97% | 0.85 | −21.20% (SEEDED reference, seed 42; standalone yfinance 2009→2026-11-18) |

Thompson row re-baselined Nov 18, 2026 (seeded, seed 42); other rows unchanged from Oct 10, 2026.
All improved modestly vs pre-fix. These are docstring-reported figures from the
module author — quote with the date/window; re-run before presenting as current.

## 9. Pseudocode

```
INPUT: daily adjusted closes for SPY, TLT, AOR, GLD, BIL
px_m = month-end closes (last trading day of month); r_exp = pct_change (5 experts)
w = [1/5]*5
for t in 0..T-1:
    record weights_hist[t] = w          # w earns month t's return
    r_port = w · r_exp[t]
    if algo == hedge:
        rel = clip(r_exp[t] / (|r_port| + 1e-12), -2, 2)   # 0 if |r_port|<1e-12
        w = w * exp(η * rel); w /= sum(w)
    elif fixedshare:
        w_h = hedge-update as above; w = (1-α)*w_h + α/5
    elif thompson:
        θ ~ Beta(α_ts, β_ts)  # SEEDED RandomState(42); w = softmax(θ*5)
        if t >= 6: update Beta posteriors by top-half trailing-6m Sharpe
place weights_hist[t] at end of month t−1 (Convention A); forward-fill daily
# runner B.shift(1) gives execution timing
```

## 10. Known deviations / maintenance notes

1. **Hedge update is non-standard:** `r_i/|r_p|` with clip(±2) is the author's
   variant, not Helmbold et al. (1998) — labeled in the docstring; do not
   describe as the paper's exact algorithm.
2. **Experts are ETF proxies,** not the library strategies the docstring
   concept ("meta over TAA strategies") describes. The docstring's opening
   narrative ("236 strategies ARE the diverse policies") belongs to
   `strategy_metatrader_nn.py` — here the working implementation is 5 ETFs.
3. **Thompson mode is SEEDED** (local `np.random.RandomState(42)`, Nov 2026) —
   results are bit-identical run to run; the 8.97% figure is the seeded
   reference (standalone yfinance 2009→2026-11-18). Previously stochastic
   (unseeded `np.random.beta`); the old 9.78% was one unseeded realization.
4. **AOR fallback** (`0.6·SPY + 0.4·AGG`) exists only in `main()`, not the
   runner path; the runner path needs real AOR prices.
