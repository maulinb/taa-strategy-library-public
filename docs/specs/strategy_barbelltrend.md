# Implementation Spec — Barbell Trend (Etienne et al. 2025, labeled reconstruction)

**File:** `strategy_barbelltrend.py` (class `BarbellTrend`)
**Source:** Alban Etienne, Jean-Jacques Ohana, Eric Benhamou, Beatrice Guez,
Ethan Setrouk & Thomas Jacquot, "Revisiting the Structure of Trend Premia:
When Diversification Hides Redundancy", Ai For Alpha, Oct 2025.
arXiv:2510.23150.
**Replication status:** LABELED RECONSTRUCTION — transparent rule-based
analogue of the paper's headline structural finding (the paper's Bayesian
horizon-reallocation machinery is not public in implementable detail).
**Spec scope:** both registry modes.

## 1. Modes

| Mode | Sleeves (trading days) | Label |
|---|---|---|
| `barbelltrend` | [20, 60, 250, 500] | Paper spec: drop the 125d sleeve |
| `barbelltrend_5` | [20, 60, 125, 250, 500] | Ablation: keep all five horizons |

Shared parameters: `TARGET_VOL = 0.10` (annual portfolio vol target),
`VOL_WIN = 60` (trading days, trailing vol estimate). `tickers` role =
`{"universe": [12 ETFs]}`.

## 2. Universe (exact tickers and roles)

**Universe (12 ETFs, fixed order):** `SPY, EFA, EEM, AGG, TLT, IEF, GLD,
DBC, VNQ, LQD, HYG, TIP` — from `data/taa_prices.csv`. No cash leg; the book
is long/short and cash earns zero (no short rebate).

## 3. Data inputs & point-in-time timing

- Daily adjusted closes of the 12 ETFs (`load_prices` from
  `data/taa_prices.csv`).
- Signals on calendar month-ends mapped to the last trading day ≤ that
  month-end (`px.index.get_indexer(month_ends_cal, method="ffill")`).
- Trailing windows only: sleeve signals use closes at `loc` and `loc − h`;
  vol uses the 60 trading days ending at `loc`; the vol-target scalar uses
  the 60 trading days ending at `loc`. All PIT.

## 4. Signal computation (per signal date T, trading-day location `loc`)

Let H = number of sleeves, N = 12, budget = 0.10 / H (equal ex-ante risk
budget per sleeve).

For each sleeve horizon h in `sleeves`:
1. `s = sign(P(loc) / P(loc − h) − 1)` per asset (time-series momentum,
   long/short). Non-finite s → 0.
2. `vol = trailing-60d daily std × √252` per asset (window
   `rets.iloc[loc−59 : loc+1]`). Non-finite or ≤ 0 → NaN.
3. `pos = s × budget / (N × vol)` — equal risk per asset within the sleeve.
   Non-finite pos → 0.

Sum across sleeves: `sig_row = Σ_h pos_h`. Skip the month if
`loc < max(sleeves) + 60` (warmup: longest sleeve + vol window) or if the
loc was already used (dedupe via `seen` set). Drop all-zero rows.

**Vol-target leverage (PIT):** for each signal row, compute the trailing-60d
ex-ante daily vol of the raw-weight portfolio:
`sig_d = std((hist × w).sum(axis=1))`, then
`L = (0.10/√252) / sig_d`, clipped to **[0.25, 5.0]** (if sig_d non-finite
or ≤ 0, L = 1.0). Multiply the row's weights by L. The scalar is identical
across sleeves, so equal risk per sleeve is preserved; it only sets overall
leverage.

## 5. Portfolio construction

- Long/short, monthly-rebalanced. Each sleeve contributes equal ex-ante
  risk; the whole book is levered/de-levered to a 10% annual vol target
  (leverage unbounded beyond the 0.25–5.0 clip on the scalar).
- No costs modeled; turnover reported raw.

## 6. Tie-breaking/edge cases

| Decision | Rule |
|---|---|
| sign of exactly 0.0 past-h return | `sign(0) = 0` → no position from that sleeve |
| Zero/NaN trailing vol | pos → 0 (no division by zero) |
| Duplicate month-end → same trading day | Second occurrence skipped (`seen` set) |
| `loc < 0` (month-end before panel start) | Skipped |

## 7. Gates/filters

None — no trend filter, no defensive leg. The fast sleeves provide
crisis-alpha convexity by flipping short; the book is always invested.

## 8. Warmup/validity/start of track record + PANEL CONTRACT declaration

- The class applies `px[uni].dropna(how="any")` itself, then requires
  `loc ≥ max(sleeves) + 60` trading days (560 for the 4-sleeve mode) of
  common-valid history.
- Reference track record starts **2009-06-30** (both modes).
- **Panel contract:** DEFAULT (runner trims to common valid period). The
  class re-trims internally to the same common-valid panel, so the runner
  pre-trim is redundant and benign — it cannot destroy warmup history the
  strategy would otherwise use, because the strategy's own first step
  discards pre-trim rows anyway.

## 9. Rebalance schedule & execution timing

- Monthly. `run()`: `B_d = B_m.reindex(px.index, method="ffill").fillna(0)`,
  `X_d = px.pct_change().add(1).fillna(1)`.
- Standalone equity: `(1 + (B_d.shift(1) × (X_d − 1)).sum(axis=1)).cumprod()`
  — Convention A: weights decided at month-end close T are effective the
  next trading day. The shared runner applies its own `B.shift(1)`.
- `res.daily_turnover = B_d.diff().abs().sum(axis=1) / 2.0`.

## 10. Worked example

One sleeve, h = 20, at month-end T. Suppose for SPY:
P(T) = 440, P(T−20) = 400 → s = sign(440/400 − 1) = +1.
Trailing-60d daily std = 0.012 → vol = 0.012 × √252 ≈ 0.1905 (19.05% ann.).
Budget = 0.10/4 = 0.025; N = 12.
pos_SPY,20d = +1 × 0.025 / (12 × 0.1905) ≈ +0.01094 (+1.094% weight).

Repeat for the other 3 sleeves and 11 assets, sum per asset. Then the
vol-target scalar: if the raw book's trailing-60d daily vol is 0.0040 vs
target daily 0.10/√252 ≈ 0.00630, L = 0.00630/0.0040 = 1.575 (within the
[0.25, 5.0] clip) → every weight × 1.575.

## 11. Reference results

Oct 17, 2026 full-library run (`data/final_summary_report.csv`), daily,
2009-06-30 → 2026-10-16:

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `barbelltrend` | 9.13% | 0.80 | −18.63% |
| `barbelltrend_5` | 10.29% | 0.89 | −18.36% |

The file's docstring reports an earlier analogue test (12-ETF universe,
2007–2026 window): 4-sleeve 8.03%/0.78/−19.6% vs 5-sleeve 8.89%/0.84/−20.1%
— same direction (the 125d sleeve ADDS Sharpe here, contrary to the paper's
claim), different window from the library run. Treat the table above as
canonical.

## 12. Known deviations

1. Bayesian horizon reallocation → fixed equal-risk sleeves.
2. Bayesian graphical cross-asset allocation → equal risk per asset within
   each sleeve (no covariance model).
3. Signal = sign of past-h-day return; the paper's exact per-horizon signal
   transform is not disclosed.
4. Monthly rebalance for all sleeves (repo convention); the paper's
   framework is higher-frequency, so the 20d sleeve is coarser here.
5. Universe = 12 liquid ETFs; the paper replicates a CTA benchmark over
   futures.

## 13. Pseudocode

```
INPUT: daily closes px for the 12 ETFs
px = px[uni].dropna(how="any"); rets = px.pct_change()
month_ends_cal = last-trading-day labels per calendar month
for each (T_cal, loc):
    if loc < 0 or loc seen: continue
    if loc < max(sleeves) + 60: continue          # warmup
    sig = zeros(12)
    for h in sleeves:
        s = sign(px[loc]/px[loc-h] - 1); s[~finite] = 0
        vol = rets[loc-59:loc+1].std() * sqrt(252); vol[~finite or <=0] = NaN
        pos = s * (0.10/H) / (12*vol); pos[~finite] = 0
        sig += pos
    B[T_cal] = sig
B = B[(B != 0).any(axis=1)]
for each row T in B:                              # PIT vol-target scalar
    loc = px.index.get_indexer([T], ffill)
    sig_d = std((rets[loc-59:loc+1] * B[T]).sum(axis=1))
    L = clip((0.10/sqrt(252))/sig_d, 0.25, 5.0) if finite and >0 else 1.0
    B[T] *= L
# execution (Convention A): B_d.shift(1) earns next-day returns
```
