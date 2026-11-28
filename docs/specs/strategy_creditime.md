# Implementation Spec — Credit-Spread Equity Timing (CreditTime)

**File:** `strategy_creditime.py` (class `CreditTime`)
**Source:** Original synthesis (Oct 2026) — no paper; "credit markets
lead equities in stress" is practitioner lore, but no single paper
prescribes these triggers. The Sahm-gated twins were added 2026-10-15
per Maulin's decision (ticket #78; research in
`research/beargate_reentry/`).
**Replication status:** not applicable (original research).
**Spec scope:** all six registry modes.

## 1. Modes

| Mode | `signal` | Defensive trigger | Sahm gate |
|---|---|---|---|
| `credit_hyg_lqd_3m` | `hyg_lqd_3m` | HYG/LQD 3m ratio return < 0 | No |
| `credit_hyg_ma10m` | `hyg_ma10m` | HYG close < 10m SMA | No |
| `credit_combined` | `combined` | either trigger (OR) | No |
| `credit_hyg_lqd_3m_sahm` | `hyg_lqd_3m` | relative trigger **and** Sahm recession | Yes |
| `credit_hyg_ma10m_sahm` | `hyg_ma10m` | absolute trigger **and** Sahm recession | Yes |
| `credit_combined_sahm` | `combined` | either trigger **and** Sahm recession | Yes |

All six share the ticker roles below. Healthy → 100% SPY; stressed
(and, for `_sahm` modes, Sahm-confirmed) → 100% IEF. Binary 100%/100%
rotation — no partial allocation, no re-entry window.

Plus 2 labeled low-drawdown extension modes (Nov 25, 2026; audit §3) —
NEW modes only, originals untouched (the `credit_hyg_ma10m` family is
not extended in this batch):

| Mode | Proxy chain | Seam | Label |
|---|---|---|---|
| `credit_combined_ext` | HYG ← VWEHX | 2007-04-11 | PROXY (different index) |
| `credit_hyg_lqd_3m_ext` | HYG ← VWEHX | 2007-04-11 | PROXY (different index) |

Same parameters as their base modes. The `_ext` modes are NOT
auto-twinned with `_sahm` — they are added after the Sahm loop in the
file. Measured overlap cost VWEHX vs HYG +0.64pp/yr
(2007-04-11→2026-11-23). The unused BIL column is dropped from the
`_ext` panel (never held). Earliest track start 2002-10-31
(runner-verified §11a).

## 2. Universe (exact tickers and roles)

| Role | Ticker | Use |
|---|---|---|
| `equity` | `SPY` | held when credit healthy |
| `hy` | `HYG` | signal: high-yield leg |
| `ig` | `LQD` | signal: investment-grade leg |
| `defensive` | `IEF` | held when credit stressed |
| `cash` | `BIL` | declared but **unused** by all six modes (kept for registry shape) |

`ALL_TICKERS = [SPY, HYG, LQD, IEF, BIL]` (strip set);
`SIGNAL_TICKERS = [HYG, LQD]` (signal-only, never held);
`INVESTABLE = [SPY, IEF, BIL]` (columns of the weight frame).
`run()` strips the input to the first date on which all five are
valid; the binding (youngest) ticker is **BIL** (incepted 2007-05-30).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for the five tickers, forward-filled
  after the strip.
- **Signal calendar:** month-ends of the stripped panel
  (`groupby(Period[M]).tail(1)` on month-end closes).
- **Sahm gate (`_sahm` modes only):** `sahm_trigger_at(signal_dates)`
  from `data/sahm_gate.py` — Sahm Rule on monthly FRED UNRATE from the
  independent `data/fred_cache.csv`: Sahm = 3m avg UNRATE − min(3m avg
  over trailing 12m) ≥ 0.5, with a **one-month release lag** (the value
  used at month-end T in calendar month M is the Sahm state through
  month M−1). Missing → `False` (gate closed = stays risk-on).
- All signal inputs are month-end closes through T, inclusive —
  trailing-only, no lookahead.

## 4. Signal computation (per signal month-end T)

On the month-end close series (`hyg`, `lqd`):

**Relative trigger (A2):**
`ratio = hyg / lqd`; `rel_ret = ratio.pct_change(3)`;
`rel_stress = rel_ret < 0.0` (strictly negative 3-month ratio return
≡ HYG underperforms LQD over 3m). `rel_valid = rel_ret.notna()`.

**Absolute trigger (A3):**
`ma10 = hyg.rolling(10).mean()` (10-month SMA of HYG month-end closes);
`abs_stress = hyg < ma10` (strict). `abs_valid = hyg.notna() &
ma10.notna()`.

**Per-mode validity and stress:**

| `signal` | `valid` | `stress` |
|---|---|---|
| `hyg_lqd_3m` | `rel_valid` | `rel_ret < 0` |
| `hyg_ma10m` | `abs_valid` | `hyg < ma10` |
| `combined` | `rel_valid \| abs_valid` | `(rel_ret < 0) \| (hyg < ma10)` |

**Allocation at T:**
```
if not valid[T]:   row stays all-zero      # A5: no signal until history exists
elif stress[T] (and, for _sahm modes, sahm_trigger_at[T] is True):
    100% IEF
else:
    100% SPY
```

NaN comparisons yield False and are additionally guarded by the
explicit validity masks — no signal is ever emitted before its inputs
exist. Warmup rows carry zero weights, never NaN.

## 5. Portfolio construction (per signal date T)

- Valid + healthy → 100% SPY; valid + stressed → 100% IEF.
- Invalid (warmup) rows are all-zero and are **dropped from the track
  record** (`B.loc[first_sig:]`, where `first_sig` = first month-end
  with a valid signal) — they are not forward-filled as positions.
- The daily frame is the monthly frame forward-filled; every live row
  sums to 1.0 (asserted within 1e-10, `RuntimeError` otherwise).
- `_sahm` modes differ only in the defensive trigger (§4); when the
  credit signal fires but Sahm does not, the portfolio stays 100% SPY.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Relative trigger | Strict `< 0`; exactly 0.0 → healthy |
| Absolute trigger | Strict `hyg < ma10`; equality → healthy |
| Combined | Logical OR of the two strict triggers |
| Validity | Explicit masks; `combined` valid if *either* leg computable |
| Sahm gate | Defensive requires credit-stress **and** `sahm_trigger_at[T] == True`; missing Sahm → risk-on |

## 7. Gates/filters

- **Sahm gate (`_sahm` twins only, ticket #78):** the defensive
  trigger fires only when the credit signal fires **and** the Sahm
  Rule signals recession. Effect per the Oct 2026 research:
  +0.7pp to +3.7pp CAGR across the 10 defensive algos, ~80% fewer
  false defensive months, at the cost of halved crisis hit rate.
- No other gate, no sizing filter, no turnover control.

## 8. Warmup, validity, and start of track record

- **Warmup:** the binding constraint is HYG history for the 10-month
  SMA. `min_history_months=10` (class attribute); the effective gate
  is the validity masks in §4.
- First valid signals on the stripped panel (strip at BIL inception
  2007-05-30):
  - `hyg_lqd_3m` / `combined` / `_sahm` twins: 3 HYG/LQD month-ends →
    **2007-08-31**;
  - `hyg_ma10m` / `credit_hyg_ma10m_sahm`: 10 HYG month-ends →
    **2008-02-29**.
  (Matches the reference starts exactly.)
- The reported track record starts at `first_sig` (the signal
  month-end itself); returns are earned from the next trading day.
- **Panel contract (Oct 18, 2026): DEFAULT — runner pre-trim to the
  common valid period is benign.** Rationale: both triggers need at
  most 10 post-inception month-ends of HYG/LQD, and the binding trim
  ticker (BIL) starts at the trim date — there is no usable pre-trim
  history for the signals. The Sahm gate loads UNRATE from the
  independent FRED cache (full history). The code's own
  `strip_until_all_tickers_valid` in `run()` reproduces the runner
  trim. **No code follow-up needed.**

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at the month-end close. The binary
  state is re-evaluated every month (no hysteresis — a healthy print
  re-enters SPY immediately).
- **Signal → execution:** Convention A — the month-end-T signal is
  decision-aligned (recorded at T) and takes effect on the next
  trading day's open (T+1) via the runner's `B.shift(1)`. No
  lookahead.
- **Between signals:** weights held constant (forward-filled daily).

## 10. Worked example

HYG/LQD month-end ratio: Jun 1.020, Jul 1.005, Aug 0.990, Sep 0.972.

- End-Sep: 3m ratio return = 0.972/1.020 − 1 = −4.7% < 0 → **stress**.
- `credit_hyg_lqd_3m`: 100% IEF effective the next trading day.
- `credit_hyg_lqd_3m_sahm`: 100% IEF only if Sahm ≥ 0.5 (through
  August, the latest released at end-Sep); otherwise stays 100% SPY.
- Suppose HYG's 10m SMA at end-Sep = 95.0 and HYG closed at 96.2:
  `hyg_ma10m` is healthy (96.2 ≮ 95.0) → `credit_combined` is still
  defensive (OR: the relative leg fired).

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `credit_hyg_lqd_3m`: **9.38% CAGR / 0.768 Sharpe / −28.28% MaxDD**
  (2007-08-31 → 2026-10-16)
- `credit_hyg_ma10m`: **11.89% CAGR / 0.834 Sharpe / −33.72% MaxDD**
  (2008-02-29 → 2026-10-16)
- `credit_combined`: **9.51% CAGR / 0.879 Sharpe / −26.79% MaxDD**
  (2007-08-31 → 2026-10-16)
- `credit_hyg_lqd_3m_sahm`: **12.18% / 0.743 / −33.72%**
  (2007-08-31 → 2026-10-16)
- `credit_hyg_ma10m_sahm`: **13.76% / 0.836 / −33.72%**
  (2008-02-29 → 2026-10-16)
- `credit_combined_sahm`: **12.27% / 0.751 / −33.72%**
  (2007-08-31 → 2026-10-16)

### 11a. Extension modes (runner-trial verified Nov 25, 2026)

MaxDD is daily-basis unless stated; the monthly-basis figure follows in
parentheses. All figures total-return legs, window ends 2026-11-23.
Overlap window reproduces the original to the digit for both modes
(max|equity-ratio − 1| ≈ 1e-15). The pre-build KNOWN DISCREPANCY
(absolute trigger valid from the start in the `_ext` vs relative-only
for the original's first ~6 months) did NOT materialize — the combined
signal agrees in every month Aug 2007–Jan 2008.

- `credit_combined_ext`: **9.33% / 0.87 / −26.79% (−23.75% monthly)**
  (2002-10-31 → 2026-11-23). Proxy chain HYG←VWEHX (PROXY, seam
  2007-04-11).
- `credit_hyg_lqd_3m_ext`: **9.11% / 0.77 / −28.28% (−25.54% monthly)**
  (2002-10-31 → 2026-11-23). Proxy chain HYG←VWEHX (PROXY, seam
  2007-04-11).

## 12. Known deviations / spec choices

1. **Original synthesis, not a paper.** Both triggers, the 0
   threshold, the 10-month window (Faber's rule applied to HYG), the
   OR combination, and the IEF defensive leg are the author's spec
   (A1–A6).
2. **BIL is declared but never held** (kept for registry shape); the
   defensive asset is always the per-mode `defensive` role (IEF).
3. **Sahm-gated twins** are a library extension (Oct 2026, #78), not
   part of any paper.
4. **Execution:** month-end signal, T+1 execution (Convention A).

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for [SPY, HYG, LQD, IEF, BIL] (stripped to first all-valid)
px = P.ffill()
prices_m = month-end closes of px
hyg, lqd = prices_m[HYG], prices_m[LQD]
rel_ret = (hyg/lqd).pct_change(3);  rel_valid = rel_ret.notna()
ma10 = hyg.rolling(10).mean();      abs_valid = hyg.notna() & ma10.notna()
if signal == "hyg_lqd_3m":  valid, stress = rel_valid, rel_ret < 0.0
elif signal == "hyg_ma10m": valid, stress = abs_valid, hyg < ma10
elif signal == "combined":  valid = rel_valid | abs_valid
                            stress = (rel_ret < 0.0) | (hyg < ma10)
if sahm-gated:  sahm = sahm_trigger_at(prices_m.index)   # independent FRED UNRATE cache
B_m = zeros over month-ends × [SPY, IEF, BIL]
for each month-end T:
    if not valid[T]:  continue                             # warmup: row stays zero
    s = stress[T]
    if sahm-gated and s:  s = sahm.get(T, False)
    B_m[T] = {IEF: 1.0} if s else {SPY: 1.0}
first_sig = first month-end with a valid signal
B = B_m ffill'd to daily, trimmed to first_sig:            # warmup rows dropped
assert live rows sum to 1.0 (tol 1e-10)
runner shifts B by 1 trading day (T+1 execution)
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
