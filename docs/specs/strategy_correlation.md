# Implementation Spec — Correlation-Based TAA (MCA / ERC / MaxDiv)

**File:** `strategy_correlation.py` (class `CorrelationTAA`)
**Source:** Varadi, Kapler & Bee (2012), "The Minimum Correlation
Algorithm" (CSS Analytics) — MCA modes; Roncalli (2013), *Introduction
to Risk Parity and Budgeting* — ERC mode; Choueifaty & Coignard (2008),
"Toward Maximum Diversification", *JPM* — MaxDiv mode; AllocateSmartly
member strategies (universe/lookback proprietary — ours documented, A2);
daaport.com 8-ETF backtest (independent validation target for
`varadi_mca`).
**Replication status:** verified replication (MCA checked against the
paper's worked 3-asset example: [50.2/30.3/19.5] vs paper [50/30/20],
§10).
**Spec scope:** all four registry modes.

## 1. Modes

| Mode | Universe | Method | Label |
|---|---|---|---|
| `us_mincorr` | US 11-ETF (§2) | `mca` | US Min Correlation (Varadi MCA) |
| `us_erc` | US 11-ETF (§2) | `erc` | US Equal Risk Contribution (Roncalli ERC) |
| `us_maxdiv` | US 11-ETF (§2) | `maxdiv` | US Max Diversification (Choueifaty) |
| `varadi_mca` | daaport 8-ETF (§2) | `mca` | Varadi MCA (daaport 8-ETF universe) |

All modes: long-only, monthly rebalance, trailing-252-trading-day
lookback of daily simple returns. They differ only in universe and
weighting method.

Plus 1 labeled low-drawdown extension mode (Nov 25, 2026; audit §3) —
NEW mode only, originals untouched (the other three modes are not
extended in this batch):

| Mode | Proxy chain | Seam | Label |
|---|---|---|---|
| `us_maxdiv_ext` | DBC ← PCRIX | 2006-02-06 | PROXY (different index) |

Same parameters as `us_maxdiv` (US 11-ETF universe, `maxdiv` method).
The `_ext` mode is NOT auto-twinned with `_sahm` — it is added after the
Sahm loop in the file. Measured overlap cost PCRIX vs DBC −0.53pp/yr
(2006–2026, audit §3.2; tracking error 10.3%/yr). Earliest track start
2005-11-30 (runner-verified §11a).

## 2. Universe (exact tickers and roles)

**US 11-ETF universe** (`us_mincorr`, `us_erc`, `us_maxdiv`):
`SPY, QQQ, IWM, EFA, EEM, VNQ, IEF, TLT, TIP, DBC, GLD`
(declared order; `self.investable` is this set **sorted
alphabetically** — the column order used in every computation).

**daaport 8-ETF universe** (`varadi_mca`):
`SPY, EFA, EEM, VNQ, IEF, TLT, DBC, GLD` (likewise sorted for
`investable`).

No cash leg, no signal-only tickers. `run()` strips the input frame to
the first date on which the mode's tickers are all valid; the binding
(youngest) ticker is **DBC** (incepted 2006-02-03) for both universes.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for the mode's universe (Yahoo
  `auto_adjust=True`).
- **Lookback:** `LOOKBACK_D = 252` trading days of **daily simple
  returns** (`pct_change`, no fill) ending at each month-end close,
  inclusive. (A1: the MCA paper used 60 weekly periods; the 252-day
  daily choice is ours.)
- **Signal calendar:** actual last trading day of each calendar month.
- At month-end m, the estimation window is the last 252 rows of daily
  returns with index ≤ m. If fewer than 252 rows exist, or any value
  in the window is NaN, **no weights are emitted** for m (warmup —
  never zero-filled).

## 4. Signal computation (per signal month-end m)

Let H = the 252×n daily-simple-return window ending at m (columns in
`investable` order), C = `H.corr(method="pearson")`, Σ = `H.cov(ddof=1)`,
σ = `H.std(ddof=1)`.

### 4a. MCA — `mca_weights(C, σ)` (Varadi mincorr2, faithful port of the paper's R code)

1. `ρ = C` with diagonal set to **0.0**.
2. `avg_i = mean of row i of ρ` — the mean is taken over all n
   columns, the zeroed diagonal contributing 0 (i.e. `avg_i =
   Σ_{j≠i} ρ_ij / n`).
3. `μ = mean(avg)`, `s = std(avg, ddof=1)`; if `s` non-finite or
   `< 1e-12`, set `s = 1e-12`.
4. Normal-inverse transform: `t = 1 − Φ((avg − μ)/s)` (Φ = standard
   normal CDF).
5. `r = rankdata(−t)` — ranks of the negated transform
   (average-rank tie handling, R-compatible).
6. Rank weights: `rw = r / Σr`.
7. Combine: `raw = rw @ (1 − ρ)` (row-vector × matrix);
   `raw = clip(raw, 0, None)` (long-only safety).
8. Vol-normalize: `w = raw / σ`, where any non-finite or ≤ 1e-12
   σ is replaced by 1e-12.
9. Normalize `w /= Σw`. If `Σw` is non-finite or ≤ 0 → **equal
   weight** fallback.

### 4b. ERC — `erc_weights(Σ)` (Roncalli, long-only, equal budgets b_i = 1/n)

1. **Cyclical coordinate descent** (primary): `x = 1/n`; repeat ≤ 2000
   sweeps: `pv = √(x′Σx)`; for each i:
   `c = Σ_i·x − Σ_ii·x_i` (i.e. Σ_{j≠i} Σ_ij x_j);
   if `Σ_ii ≤ 1e-18` skip;
   `x_i = (−c + √(c² + 4·Σ_ii·b_i·pv)) / (2·Σ_ii)`.
   Stop a sweep early when `max|x − x_old| < 1e-10`.
   Clip to ≥ 0, normalize; accept iff all finite and
   `max|RC_i/pv − b_i| < 1e-6` where `RC_i = x_i(Σx)_i/pv`.
2. **SLSQP fallback:** minimize `Σ_i(RC_i − b_i·pv)²` s.t. `Σx = 1`,
   `x ≥ 0` (maxiter 500, ftol 1e-12); accept iff success and
   `max|RC_i/pv − b_i| < 1e-4`.
3. **Inverse-volatility fallback:** `x = (1/σ)/Σ(1/σ)`.
   (Increments the module-level `_FALLBACKS["erc"]` counter.)

### 4c. MaxDiv — `maxdiv_weights(Σ, σ)` (Choueifaty convex reformulation)

1. Ridge: `Σ += I·1e-10·max(mean variance, 1e-12)` (A5, numerical
   stability). Non-finite/≤1e-12 σ → 1e-12.
2. **SLSQP:** minimize `y′Σy` s.t. `σ′y = 1`, `y ≥ 0`, from feasible
   `y0 = 1/Σσ` (maxiter 1000, ftol 1e-14).
3. `w = y/Σy`. If the solver fails or `Σy ≤ 0` → **equal weight**.
4. Diversification-ratio check: `DR(v) = σ′v/√(v′Σv)`; if
   `DR(w) < DR(equal) − 1e-8` → **equal weight**.
   (Fallbacks increment `_FALLBACKS["maxdiv"]`.)

### 4d. Monthly weight frame assembly

For each month-end m: if the 252-row window is complete and NaN-free,
`B[m] = method_weights(window)` reindexed to `investable` (NaN →
0.0); else the row stays all-zero (warmup). Every non-zero row is
asserted to sum to 1.0 within 1e-10 (`RuntimeError` otherwise).

## 5. Portfolio construction (per signal date m)

- The month-end-m weights are the target portfolio for the following
  month (no lookahead — §9).
- Monthly weights are forward-filled onto the daily index; the daily
  frame is asserted to sum to 1.0 within 1e-6 on active days.
- Long-only by construction in all three methods (MCA clips,
  ERC/CCD positive root + bounds, MaxDiv `y ≥ 0`).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| MCA rank ties | `rankdata` average ranks (R-compatible) |
| MCA degenerate (Σw ≤ 0) | Equal weight |
| ERC CCD non-convergence | SLSQP fallback → inverse-vol fallback (counted) |
| MaxDiv solver fail / DR not improved | Equal weight (counted) |
| Incomplete lookback at m | No weights (warmup row), never partial-window |
| `investable` column order | Alphabetically sorted universe (deterministic) |

## 7. Gates/filters

None — no regime gate, no cash trigger, no turnover filter. The
portfolio is always fully invested across the universe once the
lookback is complete.

## 8. Warmup, validity, and start of track record

- **Warmup:** 252 trading days of complete daily returns for **every**
  ticker in the mode's universe. `compute_valid_start_date`:
  `d0` = first all-valid date; first signal = first month-end at
  index ≥ `idx(d0) + 252`.
- Because the lookback requires all tickers, the binding constraint is
  the youngest ticker (**DBC**, 2006-02-03) — the first signal lands
  ~252 trading days later (2007-01-31 in the reference data, all four
  modes).
- `run()` strips via `strip_until_all_tickers_valid`, then
  `run_daily_direct` computes on the stripped panel; the daily track
  record is trimmed to the first valid signal date.
- **Panel contract (Oct 18, 2026): DEFAULT — runner pre-trim to the
  common valid period is benign.** Rationale: the 252-day lookback
  requires every universe ticker to have data, and the youngest
  ticker (DBC) starts exactly at the trim date — there is no usable
  pre-trim history for the estimation window (any pre-trim month-end
  would fail the all-NaN-free window check for DBC anyway).
  Computing on the full panel would produce the identical first
  signal date. **No code follow-up needed.**

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at the month-end close.
- **Signal → execution:** Convention A — `B_d` carries
  signal-date (decision-aligned) weights with **no inner shift**
  (the pre-2026-10-13 inner `.shift(1)` double-lagged signals to t+2
  and was removed); the runner's `B.shift(1)` applies the single
  one-trading-day execution lag. No lookahead.
- **Between signals:** weights held constant (forward-filled daily).

## 10. Worked example

MCA conformance check (paper's worked 3-asset example), executed
against the implementation:

- corr = [[1, .90, .85], [.90, 1, .70], [.85, .70, 1]],
  σ = [14, 18, 22]
- Implementation: **[50.2, 30.3, 19.5]** vs paper's [50, 30, 20]. ✓

Mechanics illustration (us_mincorr): at month-end m, take the trailing
252 daily returns of the 11 ETFs; compute the Pearson correlation
matrix (diagonal → 0); per-asset average correlation; normal-inverse
transform; rank; combine rank-weights with (1 − ρ); clip; divide by
asset vol; normalize. Low-correlation, low-vol assets (typically
TLT/TIP/DBC in stress) receive the largest weights — e.g. the
reference run's latest allocation: TIP 28.5%, IEF 19.2%, TLT 10.3%,
DBC 9.2%, VNQ 8.3%, SPY 5.7%, EFA 4.7%, IWM 4.1%, QQQ 3.7%,
GLD 3.6%, EEM 2.9%.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`),
all 2007-01-31 → 2026-10-16:

- `us_mincorr`: **5.43% CAGR / 0.819 Sharpe / −19.32% MaxDD**
- `us_erc`: **5.97% CAGR / 0.827 Sharpe / −19.59% MaxDD**
- `us_maxdiv`: **6.46% CAGR / 0.839 Sharpe / −22.69% MaxDD**
- `varadi_mca`: **5.40% CAGR / 0.733 Sharpe / −20.15% MaxDD**

**History:** the docstring's older figures (5.22%/0.77,
5.77%/0.78, 6.10%/0.77, 5.17%/0.69/−20.20%) pre-date the Oct 13,
2026 removal of the double-lagging inner `.shift(1)` — do not use.
The figures above are post-fix. (Sharpe = CAGR/vol, no risk-free
rate — library convention; daaport's Sharpe convention is
undisclosed, so the Sharpe gap vs daaport's 0.43 is methodological.)

### 11a. Extension modes (runner-trial verified Nov 25, 2026)

MaxDD is daily-basis unless stated; the monthly-basis figure follows in
parentheses. All figures total-return legs, window ends 2026-11-23.

- `us_maxdiv_ext`: **6.49% / 0.84 / −22.69% (−20.12% monthly)**
  (2005-11-30 → 2026-11-23). Proxy chain DBC←PCRIX (PROXY, seam
  2006-02-06). Overlap window reproduces the original to the digit
  (252d lookback fully post-seam at the original's Jan 2007 start).

## 12. Known deviations from the papers

1. **Lookback (A1):** 252 daily returns vs the MCA paper's 60 weekly
   periods; daaport's lookback is undisclosed.
2. **AllocateSmartly universe (A2):** the exact universe/lookback/
   rebalance of the three US methods are proprietary; the 11-ETF US
   multi-asset universe and 12m monthly choices are ours.
3. **MCA variant (A3):** mincorr2 (raw correlation row averages +
   normal-inverse transform), not the adjusted-matrix mincorr
   variant; both are published.
4. **ERC (A4):** equal risk budgets (1/n); long-only via the positive
   CCD root and (0, None) SLSQP bounds.
5. **MaxDiv (A5):** 1e-10 ridge on Σ for numerical stability (not in
   the paper).
6. **Execution:** month-end signal, T+1 execution (Convention A).

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for the mode's universe (stripped to first all-valid)
R = daily simple returns of P                    # pct_change, no fill
M = actual last trading day of each calendar month in P
for each signal month-end m in M (chronological):
    H = last 252 rows of R with index ≤ m
    if len(H) < 252 or H has any NaN:  emit zero weights; continue
    C = H.corr(pearson); S = H.cov(ddof=1); sig = H.std(ddof=1)
    if method == "mca":
        rho = C with diagonal = 0
        avg = row means of rho                    # Σ_{j≠i} ρ_ij / n
        mu, sd = mean(avg), std(avg, ddof=1); sd = max(sd, 1e-12)
        t = 1 - Φ((avg - mu)/sd); r = rankdata(-t); rw = r / sum(r)
        raw = clip(rw @ (1 - rho), 0, None)
        w = raw / clip(sig, 1e-12, inf); w /= sum(w)  (or equal weight if degenerate)
    elif method == "erc":
        CCD on x_i*(Σx)_i = pv/n (2000 sweeps max, tol 1e-10) → SLSQP fallback → inv-vol fallback
    elif method == "maxdiv":
        SLSQP: min y'Σy s.t. sig'y = 1, y ≥ 0 (ridged Σ); w = y/sum(y); DR check vs equal weight
    assert sum(w) == 1.0 (tol 1e-10)
    emit w as target weights for signal date m
forward-fill monthly weights to daily (no inner shift); runner shifts B by 1 (T+1)
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
