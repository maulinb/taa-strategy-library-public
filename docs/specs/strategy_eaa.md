# Implementation Spec — Elastic Asset Allocation (EAA)

**File:** `strategy_eaa.py` (class `EAA`)
**Source:** Wouter J. Keller & Edmund Butler (2015), "A Century of Generalized
Momentum: From FAA to EAA" (SSRN abstract=2543979).
**Replication status:** verified (per the file's SOURCE block; no material
deviations documented).
**Spec scope:** the `EAA` class and its single registry mode `standard`.
The file also contains plotting helpers (`plot_eaa_dashboard`,
`build_equity_and_returns`, `compute_performance`) used only by `__main__`;
they are out of scope for the backtest spec.

## 1. Modes

| Mode | Risky tickers | Cash ticker | w_R | w_V | w_C | w_S | top_frac | use_excess_returns |
|---|---|---|---|---|---|---|---|---|
| `standard` | SPY, EFA, EEM, TLT, IEF, GLD, VNQ | BIL | 1.0 | 1.0 | 1.0 | 0.0 | 0.5 | True |

All parameters live in `EAA.MODE_REGISTRY["standard"]` (aliased at module
level as `MODE_REGISTRY` for runner discovery). Note: `top_frac` is stored
but **unused** by the current `run()` — the number of holdings comes from the
paper's NTop formula (§4 Step 5); see §7.

## 2. Universe (exact tickers and roles)

**Risk universe (7 assets):** `SPY, EFA, EEM, TLT, IEF, GLD, VNQ`
(in registry order; order matters only for deterministic tie-breaking, §6).

**Cash leg:** `BIL` (SPDR Bloomberg 1–3 Month T-Bill ETF) — the crash-protection
destination and the excess-return reference.

Full traded universe = the 8 tickers above. If any is missing from the input
price panel, the implementation raises `ValueError` (fail loudly — never
silently drops a ticker).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (split- and dividend-adjusted).
  `PRICE_TYPE = "absolute"`.
- **Strict start-date filter (inside `run()`):** the panel is restricted to
  the 8 required columns and rows with any NaN are dropped
  (`dropna(how="any")`). The backtest therefore starts at the first date on
  which all 8 tickers trade. This self-trim is applied by the strategy
  itself, before any signal computation.
- **Monthly panel:** the trimmed daily panel is resampled to month-end
  (`resample("ME").last()`); monthly nominal returns = `pct_change()` of the
  month-end closes.
- **No external data:** signals use only the price panel. (`DATA_SOURCES`
  also lists `./data/vaa_deep_mf_prices.csv` as a csv source, used by the
  `__main__` fallback loader — not by the runner path.)

## 4. Signal computation (per month-end T)

Let the monthly panel have columns for the 7 risky tickers plus BIL.

**Step 1 — nominal and excess monthly returns:**
`r_nom,i(t)` = month-over-month return of ticker i.
Excess returns (paper p.10: excess for return momentum, nominal for
volatility/correlation): `r_exc,i(t) = r_nom,i(t) − r_nom,BIL(t)`.
`use_excess_returns=True` in the only mode.

**Step 2 — the three EAA parameters (rolling, on the trimmed panel):**

- `R_i(T) = (mean_1 + mean_3 + mean_6 + mean_12) / 4`, where `mean_k` is the
  trailing-k-month mean of **excess** monthly returns ending at T
  (implemented as `(rolling(1).mean() + rolling(3).mean() +
  rolling(6).mean() + rolling(12).mean()) / 4`; `rolling(1).mean()` is just
  the month's own return).
- `V_i(T)` = trailing-12-month sample std of **nominal** monthly returns.
- `C_i(T)` = trailing-12-month correlation of ticker i's nominal monthly
  returns with the equal-weight index return
  (`ew(t) = mean of nominal returns across all 8 columns`, BIL included).

Rows where any of R/V/C is NaN are dropped, so the first 12 month-ends of
the trimmed panel carry no signal (see §8).

**Step 3 — generalized momentum score:**

```
R_pos = max(R_i(T), 0)
Z_i(T) = (R_pos^w_R) * ((1 − C_i(T))^w_C) / (V_i(T)^w_V)
```

with w_R = w_V = w_C = 1.0. If `w_S != 0`, `Z = Z^w_S` (the scaling
elasticity, EAA eq. 4; 0.0 in this mode, so no-op). Then
`Z_i(T) = 0` wherever `R_i(T) ≤ 0` — only positive-return assets can hold a
positive score.

**Step 4 — crash-protection weight (paper p.3):**

`w_cp(T) = (#{ i ∈ risky universe : R_i(T) ≤ 0 }) / N`, N = 7.
Non-positive **includes exactly zero**. Cash (BIL) is excluded from both
numerator and denominator. `w_cp` becomes the BIL weight.

**Step 5 — TopX selection (paper p.4):**

`NTop = min(ceil(sqrt(N)) + 1, floor(N/2))`, at least 1.
For N = 7: `min(3 + 1, 3) = 3`.
At each month-end, take the 3 risky assets with the largest Z; if their Z
sum is positive, weight them proportionally to Z (weights sum to 1 within
the risky sleeve); otherwise the risky sleeve is empty.

**Step 6 — assemble:** risky-sleeve weights × (1 − w_cp); BIL weight =
w_cp; the row is renormalized to sum to exactly 1.0.

## 5. Portfolio construction (per month-end T)

- **Risky sleeve:** the top-3 Z-weighted assets, scaled to (1 − w_cp).
- **Cash sleeve:** `w_cp` → BIL. BIL earns its market return like any other
  leg (the Oct-10 fix removed a line that had zeroed the cash leg's
  return — see §12).
- **Execution mapping:** the month-end-T signal is executed on the **first
  trading day of month T+1** (`dt + MonthBegin(1)`, first panel date ≥ that).
  On the exec day the target weights are masked to valid (non-NaN) prices
  and renormalized; shares are set as `shares = w_target × port_val / P`.
- **Between exec days:** shares are held constant — true fixed-shares
  drift, so weights drift with prices (no rebalancing, no lookahead).
  Final daily weights are masked to valid prices and renormalized.
- **Return accounting:** `X = P.pct_change() + 1` (first row 1.0, NaN → 1.0);
  `AlgoResult(X, B_daily)`.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Top-3 ranking ties | `nlargest(3)` with `keep="first"` over the ticker-ordered row → earlier in the §2 registry order wins |
| CP count | `R ≤ 0` counts (non-positive, zero included) |
| Risky-sleeve weighting | Proportional to Z within the top-3 (not equal-weight) |
| Row normalization | Renormalized to sum 1.0 (not an assertion) |
| Zero-signal months | If top-3 Z sum is 0, risky sleeve is empty; cash takes w_cp |

## 7. Scaling elasticity and the unused `top_frac`

- `w_S` (EAA eq. 4) raises the whole Z vector to a power before selection;
  `w_S = 0.0` in `standard` means "≈ equal-weight on TopX" per the paper,
  though the code still Z-weights the top-3 (the exponent is simply not
  applied — the paper's eq. 4 with w_S = 0 would be `Z^0 = 1`, i.e.
  equal-weight; the implementation instead keeps the proportional
  Z-weights, which is the documented behavior of this build).
- `top_frac = 0.5` is accepted by the constructor and stored but never read
  in `run()` — a builder reimplementing from this spec should treat the
  NTop formula (§4 Step 5) as authoritative and may drop `top_frac`.

## 8. Warmup, validity, and start of track record

- **Warmup:** R/V/C need 12 monthly observations; the first 12 month-ends of
  the (self-trimmed) panel have no signal. The first live month-end is the
  13th month-end of the trimmed panel.
- **Track record:** starts on the first exec day (first trading day of the
  month after the first live month-end); leading all-zero rows are trimmed.
- **Panel contract (Oct 18, 2026):** DEFAULT — trim to the common valid
  period. Reasoning: the strategy's own `run()` applies exactly this trim
  (`dropna(how="any")` on its 8 tickers) before computing anything, and all
  rolling windows (1/3/6/12-month means, 12-month std/corr) are computed on
  the trimmed panel. The runner's pre-trim removes only rows the strategy
  would remove itself, so it is behavior-neutral: no signal consumes
  pre-trim history. Pre-trim-analysis bucket (a), benign. No
  `prepare_panel` override exists and none is needed — **no code follow-up**.
  (A "warmup-correct" redesign that computed the 12-month windows on the
  full panel would be a code change, not a contract declaration; it is out
  of scope for this spec.)

## 9. Rebalance schedule and execution timing

- **Frequency:** monthly, fully rebalanced on every exec day whether or not
  positions changed.
- **Signal → execution:** month-end-T close signal → executed on the first
  trading day of month T+1 (at that day's prices). The portfolio earns the
  new allocation's return from the exec day onward — no lookahead (the
  Oct-10 fix corrected an earlier mapping that executed a full month late;
  see §12).
- **Between signals:** fixed shares; weights drift with market moves.

## 10. Worked example

N = 7, NTop = 3. Suppose at month-end T the R signs are: 4 positive
(SPY, EFA, GLD, VNQ), 3 non-positive (EEM, TLT, IEF) → w_cp = 3/7 ≈ 42.86%
→ BIL. Suppose Z scores: SPY 2.1, GLD 1.4, EFA 0.9, VNQ 0.5 (others 0).
Top-3 = SPY, GLD, EFA; Z sum = 4.4. Risky weights (×(1 − 3/7) = 4/7):
SPY = (2.1/4.4)×(4/7) ≈ 27.3%, GLD ≈ 18.2%, EFA ≈ 11.7%, BIL = 42.86%.
Executed on the first trading day of month T+1; shares then drift until the
next exec day.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `standard`: **5.32% CAGR / 0.65 Sharpe / −19.48% MaxDD**
  (2008-06-02 → 2026-10-16).

## 12. Known deviations from the paper / write-up

1. **Cash-leg return (code fix, Oct 10, 2026):** an earlier version set
   `X[cash] = 1.0`, zeroing BIL's return and understating defensive-period
   returns. Current code lets BIL earn its market return.
2. **Exec-day mapping (code fix, Oct 10, 2026):** the mapping was
   `dt + MonthEnd(1)` (end of month T+1 — a full month late); it is now the
   first trading day of month T+1, matching the "last-day signal /
   first-day execution" header.
3. **`top_frac` unused** (§7) — the paper's NTop formula governs.
4. **w_S = 0 handling** (§7) — the build keeps proportional Z-weights
   rather than equal-weighting the top-3.
5. **Excess returns** use BIL as the risk-free proxy (paper: excess over the
   risk-free rate; BIL is this build's choice).

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for the 8 tickers
S = P restricted to the 8 tickers, dropna(how="any")      # strict self-trim
M = month-end closes of S; r_nom = pct_change(M)
r_exc = r_nom − r_nom[BIL]                                # excess returns
ew = r_nom.mean(axis=1)                                   # incl. BIL
R = (roll1(r_exc) + roll3(r_exc) + roll6(r_exc) + roll12(r_exc)) / 4
V = roll12_std(r_nom);  C = roll12_corr(r_nom, ew)
drop month-ends where any of R/V/C is NaN                  # 12-month warmup
for each month-end T:
    Z = clip(R,0)^1 × (1−C)^1 / V^1;  Z[R ≤ 0] = 0
    NTop = min(ceil(sqrt(7))+1, 7//2) = 3
    top3 = 3 largest Z (ties → earlier registry order)
    w_risky = top3/sum(top3) if sum > 0 else 0
    w_cp = count(R[risky] ≤ 0)/7
    w = w_risky × (1 − w_cp);  w[BIL] = w_cp;  renormalize to 1
    exec_day = first trading day ≥ first day of month T+1
    on exec_day: mask w to valid prices, renormalize, set shares = w × value / P
between exec days: shares constant (weights drift)
X = P.pct_change()+1 (first row 1, NaN→1);  return AlgoResult(X, B_daily)
```
