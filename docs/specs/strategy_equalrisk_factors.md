# Implementation Spec — Equal-Risk Value / Carry / Momentum

**File:** `strategy_equalrisk_factors.py` (class `EqualRiskFactors`)
**Source:** ORIGINAL RESEARCH synthesis (no single source paper).
Intuition from Asness–Moskowitz–Pedersen (2013), "Value and Momentum
Everywhere" (J. Finance); weighting from Qian (2005), "Risk Parity
Portfolios"; carry concept from Koijen–Moskowitz–Pedersen–Vrugt (2018),
"Carry" (JFE).
**Replication status:** n/a (original research — no source strategy to
replicate; sleeve proxies and the 63-day vol window are our spec).
**Spec scope:** the `EqualRiskFactors` implementation and both modes in
`EQUALRISK_FACTORS_MODE_REGISTRY`.

## 1. Modes

| Mode | Cross-sleeve weighting | Within-carry (SCHD/IEF) split | Purpose |
|---|---|---|---|
| `erf_base` | Inverse-vol: w_i = (1/vol_i) / Σ(1/vol_j) | Inverse-vol of SCHD vs IEF | The risk-parity strategy |
| `erf_equalweight` | 1/3 each | 50/50 | Benchmark isolating the risk-parity contribution |

Both modes share universe, signal calendar, vol estimator, and execution.
`risk_parity: True/False` in the registry is the only switch.

## 2. Universe (exact tickers and roles)

Per the Oct 10, 2026 ticker-role convention, roles live in the registry:

- `value` = **EFV** (MSCI EAFE Value; VLUE unavailable in our data).
- `carry_div` = **SCHD** (high-dividend; dividend yield as carry proxy;
  DVY unavailable).
- `carry_term` = **IEF** (term carry / duration premium).
- `momentum` = **MTUM** (MSCI USA Momentum).
- `cash` = **BIL** — declared in the registry's `tickers` but NOT used in
  the weight logic (`investable = [EFV, SCHD, IEF, MTUM]`); the portfolio is
  always fully invested across the three sleeves. Documented for
  attribution; a builder must not allocate to it.

Sleeves: value = EFV; carry = SCHD+IEF (internally weighted); momentum =
MTUM. Missing any of the four sleeve tickers → `ValueError`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes for the four sleeve tickers.
- **Signal calendar:** actual last trading day of each calendar month
  (groupby `to_period("M")`, tail(1)).
- **Vol estimator:** trailing 63-trading-day daily-return standard
  deviation × √252, `min_periods=42`, evaluated at each month-end
  (our choice — standard in risk-parity practice, not sourced to a paper).
- Signals use only data available at the month-end decision — no lookahead.

## 4. Signal computation (per signal date T)

**Step 1 — within-carry split (SCHD vs IEF), monthly.**
At month-end T, compute trailing-63d vols of SCHD and IEF daily returns.
If either vol is NaN or ≤ 1e-6 (warmup), no carry weights are emitted for
T. Otherwise:
- `erf_base`: w = (1/v_SCHD, 1/v_IEF) / (1/v_SCHD + 1/v_IEF).
- `erf_equalweight`: w = (0.5, 0.5).

**Step 2 — carry sleeve daily return series.** Expand the monthly
within-carry weights to daily (reindex onto the union of month-ends and
daily dates, forward-fill). Apply the one-day execution lag inside the
sleeve (`carry_w_d.shift(1)`) so the sleeve keeps its original T+1
economics. Carry daily return = Σ of the two legs' weighted daily
returns. Warmup days (no carry position yet) are masked so carry vol stays
NaN there.

**Step 3 — sleeve vols at month-ends.** Build the three sleeve daily-return
series (value = EFV daily returns; carry = the series from Step 2;
momentum = MTUM daily returns) and compute the trailing-63d vol of each at
every month-end.

**Step 4 — cross-sleeve weights.** At month-end T, if any sleeve vol is NaN
or ≤ 1e-6, emit no position (warmup). Otherwise:
- `erf_base`: sleeve weight sw_i = (1/vol_i) / Σ(1/vol_j).
- `erf_equalweight`: sw_i = 1/3.
Map sleeve weights onto tickers: EFV ← sw_value, MTUM ← sw_momentum,
SCHD ← sw_carry × w_carry_in[SCHD], IEF ← sw_carry × w_carry_in[IEF].

**Weight invariant:** every non-zero monthly row sums to exactly 1.0
(checked to 1e-10; violation is a hard `RuntimeError`, not a silent
renormalize). No leverage, no volatility target.

## 5. Portfolio construction (per signal date T)

- The monthly weight frame B (tickers × month-ends) is the full portfolio:
  three sleeves, four tickers, weights summing to 1.0.
- There is no cash buffer and no third sleeve — the carry sleeve's internal
  SCHD/IEF split is the only within-sleeve structure.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Equal vols | Inverse-vol formula handles ties continuously (no discrete tie-break needed) |
| Zero/NaN vol | Treated as warmup — no position emitted that month (never divides by zero) |
| Equal-weight mode | Exact 1/3 sleeve weights; exact 0.5/0.5 within carry |
| Weight sums | Hard error if a non-zero row deviates from 1.0 beyond 1e-10 |

## 7. Carry-sleeve construction detail

The carry sleeve is itself a mini monthly-rebalanced portfolio: its
SCHD/IEF weights are set at month-ends from trailing vols, expanded to
daily, shifted by one day (execution lag), and its realized daily returns
feed the sleeve-level vol estimator. This nesting is the only place the
strategy bakes the execution lag into B itself (Step 2); the outer
cross-sleeve weights follow Convention A (decision-date B, runner applies
the lag).

## 8. Warmup, validity, and start of track record

- **Warmup is vol-estimator warmup:** no weights before all three sleeve
  vols are valid — ~2×63 trading days of history after the youngest
  ticker (MTUM, inception 2013-04-18, the binding constraint). Class-level
  `min_history_months = 7`.
- `compute_valid_start_date` = first month-end with a full (non-warmup)
  allocation; the daily track record starts there (leading rows trimmed).
  Reference data: first valid month-end 2013-08-30.
- **Panel contract (Oct 18, 2026):** DEFAULT — the runner may trim to the
  common valid period. The strategy itself strips to first-all-valid
  (`run()` → `strip_until_all_tickers_valid`) and the 63-day vol warmup is
  post-trim by construction; there is no pre-trim history the indicator
  could consume. No `prepare_panel` override; no code follow-up pending.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. The full portfolio (including the
  carry sleeve's internal split) is rebalanced to the new inverse-vol
  weights every month-end.
- **Signal → execution:** month-end signals apply to the following month
  (Convention A — B holds decision-date weights; the runner's `B.shift(1)`
  applies the one-day execution lag). The carry sleeve's internal leg is
  the exception: its lag is baked in at construction (§7).
- **Between signals:** target weights held constant (forward-filled) daily;
  no intra-month trading.
- **Daily returns accounting:** r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1).

## 10. Worked example

At month-end T, trailing-63d annualized vols: EFV 14.0%, carry sleeve
11.0%, MTUM 17.0%.
- `erf_base`: inverse vols 7.143, 9.091, 5.882 → sum 22.116 →
  sw = (32.3%, 41.1%, 26.6%).
  Within carry, SCHD vol 15.0%, IEF vol 8.0% → (6.667, 12.5)/19.167 =
  (34.8%, 65.2%).
  Final: EFV 32.3%, SCHD 41.1%×34.8% = 14.3%, IEF 41.1%×65.2% = 26.8%,
  MTUM 26.6%. Sums to 100%.
- `erf_equalweight`: EFV 33.33%, SCHD 16.67%, IEF 16.67%, MTUM 33.33%.
Weights take effect the next trading day.

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv` — the Oct 17, 2026 full-library run
(file written 2026-10-18). (The file's docstring still says "not
included (uncommitted)" — stale; the rows below are from the run.)

| Mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `erf_base` | 2013-08-30 → 2026-10-16 | 7.64% | 0.875 | −19.23% |
| `erf_equalweight` | 2013-08-30 → 2026-10-16 | 10.50% | 0.793 | −28.85% |

Risk-parity marginal contribution (base − equalweight): CAGR −2.86pp,
Sharpe +0.08, MaxDD +9.6pp — risk parity trades return for a shallower
drawdown, exactly the intended effect. No published numbers exist for this
construction; report standalone.

## 12. Known deviations from the paper / write-up

No source paper — labeled original-research synthesis. Flagged assumptions
(A1–A4): factor-ETF proxies stand in for academic factors (EFV for value,
SCHD dividend yield for carry, MTUM for momentum; VLUE/DVY from the task
spec are absent from `data/taa_prices.csv`); 63-trading-day vol window
(min 42 obs) is our choice; term carry via IEF and the inverse-vol
within-carry split are our construction; no leverage / no vol target
(weights sum to 1.0). BIL is declared in the registry but unused.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for [EFV, SCHD, IEF, MTUM]
strip P to first all-valid date
M = actual last trading day of each calendar month
rets = daily pct-changes of P
vol63(X, T) = std of last 63 trading days of X ending at T (min 42 obs) × sqrt(252)
for each month-end T in M:
    # within-carry split
    vS, vI = vol63(rets.SCHD, T), vol63(rets.IEF, T)
    if either NaN or ≤1e-6:  carry monthly weights at T = none (warmup); continue
    cw = inverse-vol(vS, vI)  [base]  or  (0.5, 0.5)  [equalweight]
    # carry sleeve daily returns (own monthly rebalance, lag baked in)
    carry_w_daily = ffill(cw to daily).shift(1);  carry_rets = Σ carry_w_daily × leg rets
    mask carry_rets to NaN where carry_w_daily sums to ~0        # vol stays NaN in warmup
    # sleeve vols
    vV, vC, vM = vol63(rets.EFV, T), vol63(carry_rets, T), vol63(rets.MTUM, T)
    if any NaN or ≤1e-6:  emit zero weights; continue            # warmup
    sw = inverse-vol(vV, vC, vM)  [base]  or  (1/3, 1/3, 1/3)    [equalweight]
    w[EFV] = sw.value;  w[MTUM] = sw.momentum
    w[SCHD] = sw.carry × cw.SCHD;  w[IEF] = sw.carry × cw.IEF
    assert sum(w) == 1.0 (tol 1e-10); emit w for T               # Convention A
# daily: ffill monthly weights to trading days (no inner shift);
# track record starts at first month-end with a full allocation;
# runner applies the one-day execution lag (B.shift(1))
portfolio daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```
