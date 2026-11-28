# Implementation Spec — Absorption Ratio Timing (Kritzman, Li, Page & Rigobon 2011)

**File:** `strategy_absorption.py` (class `AbsorptionRatio`)
**Source:** Kritzman, M., Li, Y., Page, S. & Rigobon, R. (2011),
"Principal Components as a Measure of Systemic Risk", *Journal of
Portfolio Management*, 37(4), 112–126 (https://doi.org/10.3905/jpm.2011.37.4.112).
**Replication status:** FAITHFUL RECONSTRUCTION of the paper's *measure*
and its documented market implications. The paper does not publish a
complete month-by-month trading rule — the standardized-shift timing rule
is the practitioner implementation of the paper's findings, labeled
where we choose.
**Spec scope:** both modes in `ABSORPTION_MODE_REGISTRY`. Note the
non-standard entry point: the class implements **`run(S,
initial_wealth=10000.0)`** (no `run_daily_direct`, no `n_jobs`
parameter) — §13.

## 1. Modes

| Mode | When dAR > +1 | When dAR < −1 | Middle band | Legs |
|---|---|---|---|---|
| `absorption_3way` | 100% SHY | 100% SPY | 50% SPY / 50% TLT | risk=SPY, bond=TLT, cash=SHY |
| `absorption_binary` | 100% SHY | 100% SPY | 100% SPY | risk=SPY, cash=SHY |

Shared parameters (from registry): `n_pc = 2` eigenvectors,
`cov_window = 252` trading days, `short_window = 21` days,
`long_window = 252` days, `z_threshold = 1.0`.
PCA panel (signal only): `["SPY", "TLT", "GLD", "EFA", "QQQ", "IEF"]`.

## 2. Universe (exact tickers and roles)

| Role | Ticker | Mode(s) |
|---|---|---|
| PCA panel (signal computation) | SPY, TLT, GLD, EFA, QQQ, IEF | both |
| `risk` | SPY | both |
| `bond` | TLT | 3way only |
| `cash` | SHY | both |

`run()` raises `ValueError` listing any missing ticker among
`panel ∪ tickers.values()` — fail loudly, never silently drops.
DATA_SOURCES yahoo: EFA, GLD, IEF, QQQ, SHY, SPY, TLT.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes from the runner panel `S`
  (sorted by index inside `run`). No self-loading.
- **Returns:** `rets = taa_daily[panel].pct_change().dropna()` — daily
  simple returns of the 6-ETF PCA panel.
- **Signal calendar:** monthly — the **last trading day of each calendar
  month** (`groupby(to_period("M")).tail(1)` on rows with any data; the
  Oct-15 #196 fix replaced calendar month-end labels, which had surfaced
  the signal a day late after the runner's shift).
- The monthly dAR value is the daily dAR series sampled at the month-end
  trading day (`dar.reindex(month_ends, method="ffill")` — exact on
  trading-day labels; NaN during warmup). No lookahead: every covariance
  window ends strictly before/at the signal date.

## 4. Signal computation (per signal date T = month-end)

**Daily absorption ratio** (for each trading day d with ≥ 252 prior
return observations):

AR(d) = Σ_{j=1}^{2} λ_j(d) / Σ_{j=1}^{6} λ_j(d)

where λ_j(d) are the eigenvalues (descending) of the sample covariance
of the 6-ETF panel's daily returns over [d−252, d). Computed in a Python
loop with `np.linalg.eigvalsh` per day (252-day window, `cov()` default
ddof=1). Days where the eigendecomposition fails or total variance ≤ 0
are left NaN (skipped, never zero-filled).

**Standardized shift** (monthly adaptation of the practitioner's
15d/1y version):

dAR(T) = ( mean{AR over last 21 days} − mean{AR over last 252 days} )
         / std{AR over last 252 days}

(rolling means/std on the daily AR series; zero std → NaN via
`replace(0, np.nan)`.)

**Position rule** (comparisons strict):
- dAR(T) > +1.0 → 100% SHY (defensive)
- dAR(T) < −1.0 → 100% SPY (risk-on)
- otherwise → 50% SPY / 50% TLT (3way) or 100% SPY (binary)

dAR exactly ±1.0 falls in the middle band. NaN dAR (warmup) → no weights
that month (skipped).

## 5. Portfolio construction (per signal date T)

Single decision per month per the §4 rule; weights sum to 1.0 by
construction (one leg at 1.0, or 0.5/0.5). No leverage, no residual cash.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| dAR exactly +1.0 / −1.0 | strict `>` / `<` → middle band |
| Eigendecomposition failure or total variance ≤ 0 | day skipped (NaN), never zero-filled |
| Zero rolling std of AR | → NaN dAR (division guarded) |
| Warmup NaN dAR | month skipped (no weights) |

## 7. Gates/filters

The ±1σ dAR rule IS the gate. No separate volatility filter, no
absolute-momentum confirmation. Note the paper's finding that AR
measures *fragility, not direction* — the rule treats a positive shift
as defensive regardless of market direction, and AR can stay elevated
through strong coordinated bull markets (false-positive source).

## 8. Warmup, validity, and start of track record

- **Warmup:** 252 trading days for the first AR value, then 252 more
  days for the long-window mean/std of dAR → first valid dAR ≈ 504
  trading days (~2 years) after the panel's first return observation.
  `first_ok = dar_m.dropna().index.min()`; month-ends before it are
  skipped.
- **Track-record start:** `run()` trims `X_d`/`B_d` to the first daily
  index ≥ `first_ok`. Reference start: **2006-10-31** (file docstring's
  2006-11-30 was an earlier runner path; the table in §11 is reference).
- **Panel contract:** FULL PANEL IN, self-trim — **code follow-up
  pending**. Reasoning: the signal consumes ~504 trading days of
  history in rolling windows; the runner's `dropna(how="any")` pre-trim
  would destroy up to the full AR warmup for the earliest signals
  (pretrim bucket (b), heuristic) and shift the first valid signal. The
  strategy already self-trims correctly inside `run()` (skips warmup
  months; trims `X_d`/`B_d` to `first_ok`). The runner should hand this
  strategy the **untrimmed panel** (via the `prepare_panel` contract /
  WARMUP_CORRECT-style opt-out) and let it trim its own track record.
  **Do NOT modify the strategy code in this task** — flagged for the
  runner-side change per AGENT_PROCEDURES §7.1.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, on the last trading day of each
  month. Fully rebalanced every month.
- **Signal → execution:** the dAR decided from data through close T is
  recorded in `Bm` at T; `B_d = Bm.reindex(daily_index, method="ffill")`
  forward-fills between month-ends; the runner's `B.shift(1)` applies
  the one-trading-day execution lag (effective T+1, no lookahead).
- **Between signals:** weights held constant (forward-filled daily).

## 10. Worked example

Suppose at month-end T the daily AR series gives: 21-day mean AR = 0.82,
252-day mean = 0.68, 252-day std = 0.10 → dAR = (0.82−0.68)/0.10 = +1.4
> +1 → **100% SHY** next month (both modes). If instead the 21-day mean
were 0.60 → dAR = −0.8 (middle band) → 3way: 50% SPY / 50% TLT; binary:
100% SPY.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`),
window 2006-10-31 → 2026-10-16:

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `absorption_3way` | 6.88% | 0.65 | −19.44% |
| `absorption_binary` | 7.11% | 0.49 | −39.33% |

(File docstring's 2026-10-15 figures — 3way 5.41%/0.66/−17.82%,
binary 5.81%/0.54/−26.64% from 2006-11-30 — were measured on the
standalone path right after the #196 last-trading-day fix; the table
above from the Oct-17 full-library run is the reference.)

## 12. Known deviations from the paper

1. **Panel:** paper uses 51 industry/country indices; we use 6 liquid
   ETFs (same concept, coarser panel).
2. **k = 2 eigenvectors** is our choice (the paper uses a fixed small
   number of eigenvectors).
3. **Monthly cadence** vs the paper's event-study framing; the ±1σ
   standardized-shift rule is the practitioner's implementation, not the
   paper's.
4. Execution at T+1 (library no-lookahead convention).

## 13. Pseudocode

```
INPUT: daily adjusted-close panel S from runner (sorted by index)
need = {SPY,TLT,GLD,EFA,QQQ,IEF} ∪ mode legs; raise ValueError if any missing
rets = S[panel].pct_change().dropna()
for each trading day d with ≥252 prior return obs:          # Python loop
    Σ = cov(rets[d−252 : d])                                  # sample cov, ddof=1
    λ = descending eigenvalues of Σ                           # eigvalsh
    AR[d] = (λ1 + λ2) / Σλ   (skip day if linalg fails or Σλ ≤ 0)
dAR = (AR.rolling(21).mean() − AR.rolling(252).mean()) / AR.rolling(252).std()
M = last trading day of each calendar month in S
dAR_m = dAR sampled at M (ffill on trading-day labels)
for each month-end T in M:
    if dAR_m[T] is NaN:  emit zero; continue
    z = dAR_m[T]
    if z > +1:       w = {SHY: 1.0}
    elif z < −1:     w = {SPY: 1.0}
    else:            w = {SPY: 0.5, TLT: 0.5}   (3way)  or  {SPY: 1.0} (binary)
    emit w at T
trim X_d, B_d to first daily index ≥ first valid dAR date (§8)
forward-fill monthly weights daily; effective next trading day (runner B.shift(1))
portfolio daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
NOTE: entry point is run(S, initial_wealth=10000.0) — no run_daily_direct,
no n_jobs. res.absorption_ratio / res.dar carry the daily diagnostic series.
```
