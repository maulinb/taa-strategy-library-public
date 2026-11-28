# Implementation Spec — Black-Litterman Sector Rotation (l3wisdang 2025)

**File:** `strategy_sector_blacklitterman.py` (class
`BlackLittermanSector`)
**Source:** l3wisdang (2025), "black-litterman-sector-rotation"
(GitHub: https://github.com/l3wisdang/black-litterman-sector-rotation).
**Replication status:** labeled reconstruction (re-implemented from
the survey description; the GitHub code was not re-read line-by-line).
**Spec scope:** the `BlackLittermanSector` class and its 2 registry
modes (`MODE_REGISTRY` — note: this file names it `MODE_REGISTRY`).
**Frequency note:** this is a **monthly** strategy
(`run_monthly_direct`); there is no daily signal path.

## 1. Modes

| Mode | Rule |
|---|---|
| `bl_sector` | 12-1 momentum views → Black-Litterman → max-Sharpe MVO, 40% cap |
| `bl_ew_benchmark` | Equal-weight over available sectors (non-paper comparison mode) |

Per-mode parameters (module constants, shared):

| Parameter | Value | Meaning |
|---|---|---|
| `MOM_LOOKBACK` | 12 | momentum formation window (months) |
| `MOM_SKIP` | 1 | skip most recent month (12-1) |
| `N_VIEW_LONG` / `N_VIEW_SHORT` | 3 / 3 | view ETFs: top-3 long, bottom-3 short |
| `COV_MONTHS` | 36 | trailing months for Ledoit-Wolf covariance |
| `COV_MIN` | 24 | minimum covariance-window observations |
| `MAX_W` | 0.40 | per-asset cap in the MVO |
| `DELTA` | 2.5 | BL risk-aversion |
| `TAU` | 0.05 | BL scaling |
| `OMEGA_SCALE` | 0.05 | view-uncertainty scale |
| `MIN_VALID_ETFS` | 6 | minimum ETFs with full data |
| `COST_BPS` | 0.0002 | 2bps on traded value |

## 2. Universe (exact tickers and roles)

11 SPDR sector ETFs (`_TICKERS["sectors"]`, in this order): XLU, XLP,
XLV, XLK, XLY, XLI, XLB, XLC, XLE, XLF, XLRE.

| Role | Value |
|---|---|
| `sectors` | the 11 XL* tickers above |
| `cash` | `"none: long-only MVO, always fully invested (no cash leg)"` — descriptive string, not a ticker |

## 3. Data inputs and point-in-time timing

- **Prices:** `data/sector_etf_prices_11.parquet` (1998-12-22 →
  2026-10-09), self-loaded by `load_etf_monthly` and converted to
  **monthly returns** (`month_end(px, "last").pct_change()`). On clean
  builds without the parquet, falls back to the shared price cache.
- If `prices_daily` is supplied AND contains all sector columns, it is
  converted daily→monthly the same way; otherwise the parquet is used.
- **Working universe per formation month f:** ETFs fully observed in
  BOTH the 12-1 momentum window and the 36m covariance window. XLRE
  (inception 2015) is ranked only when available; at least
  `MIN_VALID_ETFS = 6` required.

## 4. Signal computation (per formation month f)

1. **12-1 momentum:** `mom = Π(1 + r) − 1` over the 12 monthly returns
   ending at month f−1 (code: `hist.iloc[f−12 : f]` rows of the
   through-f history — 12 rows ending one month before f; skip=1).
   Requires f ≥ 13.
2. **Views:** rank working-universe ETFs by mom; top-3 = long views,
   bottom-3 = short views (6 view ETFs).
3. **Covariance:** Ledoit-Wolf shrinkage on the trailing up-to-36
   monthly returns through f (min 24 obs) of the working universe.
4. **Black-Litterman posterior:**
   - Equilibrium: `Π = δ·Σ·w_eq`, `δ = 2.5`, `w_eq = 1/11` over the
     full 11-list (documented assumption — no cap-weight series).
   - Pick matrix P (6 × n_cc): P[i, view ETF i] = 1.
   - `Q[i]` = signed 12-1 cumulative momentum of view ETF i
     (documented: raw signed momentum, not ±1).
   - `Ω = 0.05 · diag(diag(P·Σ·Pᵀ)) + 1e-10·I`.
   - `μ_bl = ((τΣ)⁻¹ + PᵀΩ⁻¹P)⁻¹ · ((τΣ)⁻¹Π + PᵀΩ⁻¹Q)`, `τ = 0.05`.
5. **Portfolio:** long-only max-Sharpe MVO on the working subset:
   `max μ'w / √(w'Σw)` s.t. `Σw = 1`, `0 ≤ w ≤ 0.40` (scipy SLSQP;
   Σ + 1e-8·I). **On optimizer failure: fall back to equal weight**
   over the working subset (counted in `_opt_fallbacks`).
6. Weights for non-working ETFs = 0.

## 5. Portfolio construction

`_monthly_weights`: for each month index m (m ≥ 13), `f = m−1` —
formation at end of month f, **earns month m**. `Bm[f] = w` (decision
weights at close of formation month). `bl_ew_benchmark`: `Bm[f] =
1/len(avail)` over ETFs with any history through f (min 6). Rows
before the first signal are trimmed. Fully invested, long-only,
Σw = 1.

## 6. Tie-breaking and edge cases

| Decision | Rule |
|---|---|
| Momentum rank ties | `sort_values(ascending=False)` — pandas default; no explicit tie-break |
| Covariance window < 24 obs or < 6 valid ETFs | No signal that month |
| Optimizer failure | Equal-weight fallback (counted) |
| XLRE pre-2015 | Excluded from the working universe until fully observed |

## 7. Costs

2bps on traded value:
`traded = Bm.diff().abs().sum(axis=1)` (first row = full initial
trade); `net = gross − COST_BPS·traded`.

## 8. Warmup, validity, and start of track record

- Binding: 13 formation months + 36m covariance history → first live
  formation ≈ **2002-01** in the reference data (docstring's full
  window starts there).
- **Panel contract:** no `prepare_panel` override. The strategy
  **self-loads** the sector parquet and works in monthly frequency;
  the runner's daily panel contract is effectively moot.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. `Bm[f]` = weights decided at close
  of formation month f, earning month f+1 (next-month execution).
- The file's own `run_monthly_direct` computes net returns with
  `Bm.shift(1)` internally — consistent with the runner/AlgoResult
  Convention A (decision weights in `res.B`; the shift is applied by
  the consumer exactly once).

## 10. Worked example (pipeline sketch)

Formation month f = 2021-06-30. Working universe: 11 ETFs (XLRE now
has history). 12-1 momenta: XLE +41%, XLF +33%, XLB +28%, …, XLU
−4%, XLP −6%, XLV −8%. Views: long {XLE, XLF, XLB}, short {XLU, XLP,
XLV}; Q = (+0.41, +0.33, +0.28, −0.04, −0.06, −0.08). Ledoit-Wolf Σ on
36m through f. Π = 2.5·Σ·(1/11). Posterior μ_bl blends the six views
with equilibrium; max-Sharpe MVO with 40% cap yields e.g.
XLE 0.32, XLF 0.24, XLI 0.18, XLK 0.14, XLB 0.12 (sums to 1.0).
Recorded at 2021-06-30; earns July 2021.

## 11. Reference results (for validation, not for fitting)

Docstring validation (labeled reconstruction; monthly; 2bps):

| Mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `bl_sector` | full 2002-01 → 2026-10 | **12.11%** | **0.88** | **−40.69%** |
| `bl_sector` | claimed 2016-2024 window | **14.00%** | **0.96** | **−16.42%** |
| (claimed by source, 2016-2024) | — | 15.2% | 0.66 | −14.0% |
| `bl_ew_benchmark` | 2016-2024 | 12.88% | 0.88 | −22.64% |

(Close on CAGR and MaxDD vs the claim; our Sharpe higher — Sharpe
conventions may differ. Claimed benchmark 2016-2024: 11.0%/0.41/−23.1%.)

## 12. Known deviations / documented assumptions

1. Neutral prior `w_eq = 1/11` equal weight (no cap-weight data).
2. `Q` = signed 12-1 momentum of the 6 view ETFs.
3. `Ω = 0.05·diag(PΣP')`; `τ = 0.05`; `δ = 2.5`.
4. Long-only MVO (0 ≤ w ≤ 0.40, Σw = 1) — the documented reading of
   the 40% cap; EW fallback on optimizer failure.
5. XLRE ranked only when available; min 6 valid ETFs.
6. 2bps costs; monthly rebalance; next-month execution.

## 13. Pseudocode

```
INPUT: monthly returns R (11 XL* ETFs, month-end rows)
for each month index m with f = m-1 >= 13:
    hist = R[0..f]
    mom  = prod(1 + hist[f-12 .. f-1]) - 1          # 12-1 momentum
    cov_hist = hist[max(0,f-35) .. f]               # up to 36m
    cc = ETFs fully observed in both windows; need >=24 rows and >=6 ETFs
    longs, shorts = top-3 / bottom-3 of mom[cc]
    Sigma = LedoitWolf(cov_hist[cc])
    Pi = 2.5 * Sigma @ (1/11)
    P = pick matrix (6 x |cc|);  Q = signed mom of the 6 view ETFs
    Omega = 0.05*diag(diag(P Sigma P')) + 1e-10 I
    mu_bl = inv(inv(0.05*Sigma) + P'@inv(Omega)@P) \
            @ (inv(0.05*Sigma)@Pi + P'@inv(Omega)@Q)
    w = max-Sharpe MVO(mu_bl, Sigma, 0<=w<=0.40, sum=1)  # SLSQP
    on failure: w = equal weight over cc
    Bm[f, cc] = w                                       # earns month m=f+1
# consumer shifts Bm once (next-month execution); costs 2bps on traded value
```

## 14. Notes / honest ambiguity flags

1. **Per-mode attribution:** the docstring's full-window figures
   (12.11%/0.88/−40.69%, 2002-01→2026-10) sit under a general
   "Validation: Ours (labeled reconstruction…)" bullet without naming
   the mode — they are presumably `bl_sector`, but this is not
   stated. **`bl_ew_benchmark` has no full-window figures recorded**
   (only the 2016-2024 row: 12.88%/0.88/−22.64%). Re-run before
   quoting either mode's full-window numbers.
2. This is a **monthly-frequency** strategy; a builder must not
   implement a daily signal path.
3. `Q` uses raw signed momentum magnitudes (not unit ±1 views) — a
   documented interpretation of the source, not a verified paper fact.
