# Implementation Spec — Robust Asset Allocation (Alpha Architect / PortfolioDB batch)

**File:** `strategy_robustaa.py` (class `RobustAssetAllocation`)
**Source:** Wesley Gray / Jack Vogel (Alpha Architect) (2017), "The Robust Asset
Allocation (RAA) Index" — https://alphaarchitect.com/the-robust-asset-allocation-raa-index/
**Implementation lineage:** nick-m-hub/portfoliodb
`scripts/auto-returns/tactical/alpha_architect.py`
(PortfolioDB cards: https://www.portfoliodb.com/portfolios/robust-asset-allocation-balanced
— 9.65% CAGR / 0.75 Sharpe / −12.0% MaxDD over 51y, trailing 1Y +20.5%;
https://www.portfoliodb.com/portfolios/robust-asset-allocation-aggressive
— 10.17% CAGR / 0.66 Sharpe / −15.51% MaxDD, trailing 1Y +25.3%).
**Replication status:** verified replication.
**Spec scope:** the `RobustAssetAllocation` class and its 2 registry modes
(`raa_balanced`, `raa_aggressive`).

## 1. Modes

| Mode | Base allocation | Registry `base_weights` (role → weight) |
|---|---|---|
| `raa_balanced` | 40% equity / 40% real / 20% bonds | momentum 0.10, value_us 0.10, value_intl 0.10, equity_intl 0.10, reit 0.20, commodity 0.20, bond 0.20 |
| `raa_aggressive` | 80% equity / 10% real / 10% bonds | momentum 0.20, value_us 0.20, value_intl 0.20, equity_intl 0.20, reit 0.05, commodity 0.05, bond 0.10 |

Both modes share identical signal logic and parameter defaults; they differ
only in the base weights.

Per-mode parameters (identical defaults for both modes unless overridden at
construction):

| Parameter | Default | Meaning |
|---|---|---|
| `tmom_months` | 12 | Time-series momentum lookback, months |
| `sma_months` | 10 | Moving-average lookback, months |

## 2. Universe (exact tickers and roles)

Per-algorithm roles, declared in `ROBUSTAA_MODE_REGISTRY` (identical for both
modes); the Algo logic resolves roles to tickers from the registry, never
from literals:

| Role | Ticker |
|---|---|
| `momentum` | MTUM (iShares MSCI USA Momentum Factor) |
| `value_us` | IWD (iShares Russell 1000 Value) |
| `value_intl` | EFV (iShares MSCI EAFE Value) |
| `equity_intl` | EFA (iShares MSCI EAFE) |
| `reit` | VNQ (Vanguard Real Estate) |
| `commodity` | DBC (Invesco DB Commodity Index Tracking) |
| `bond` | IEF (iShares 7–10 Year Treasury) |
| `cash` | BIL (SPDR Bloomberg 1–3 Month T-Bill) |

The 7 non-cash tickers are the "funds" (base-weight carriers); `cash`
(BIL) is the defensive destination only. If any of the 8 tickers is missing
from the input panel, `compute_valid_start_date` raises `ValueError`
(fail loudly).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (dividend- and split-adjusted; e.g.
  Yahoo Finance `auto_adjust=True` closes), declared via `DATA_SOURCES`
  (`"yahoo": [BIL, DBC, EFA, EFV, IEF, IWD, MTUM, VNQ]`).
- **Signal calendar:** month-ends are the **last row present in the panel
  within each calendar month** (`groupby(index.to_period("M")).tail(1)`),
  i.e. last trading days — not calendar `resample("ME")`.
- **No lookahead:** signals use only data through the signal month-end.

## 4. Signal computation (per signal date T)

Let C_a(T) be the month-end close of fund a on signal date T.

**Signal 1 — time-series momentum (TMOM):**

TMOM_a(T) = pct_change(12) of month-end closes of a at T  (= 12-month total
return)

Positive iff `TMOM_a(T) > TMOM_BIL(T)` (**strict** `>`). If either side is
NaN, the TMOM signal is treated as **negative** (defensive).

**Signal 2 — moving average (MA):**

SMA10_a(T) = mean of the last 10 month-end closes of a, including T

Positive iff `C_a(T) >= SMA10_a(T)` (**`>=`**). If SMA is NaN (insufficient
history), the MA signal is treated as **negative** (defensive).

**Graduated allocation per fund a** (n_pos = number of positive signals):

- n_pos == 2 → 100% of a's base weight to a
- n_pos == 1 → 50% of a's base weight to a, 50% to BIL
- n_pos == 0 → 0% to a, 100% of a's base weight to BIL

Base weights always sum to 1.0 across the 7 funds; the construction therefore
sums to 1.0 by construction (verified to 1e-10 each month-end; violation is
a hard `RuntimeError`, not a silent renormalize).

## 5. Portfolio construction (per signal date T)

- For each fund a with base weight b_a: apply the graduated rule above.
- BIL accumulates all defensive flows; no other ticker is traded.
- Weight invariant: monthly weights across the 8 tickers sum to exactly 1.0.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| TMOM | Strict `>`: asset 12m return must EXCEED BIL's 12m return |
| MA | Non-strict `>=`: price at-or-above 10m SMA counts positive |
| Missing/insufficient data | Both signals treated as negative (100% of that fund's base weight to BIL) |

## 7. Warmup and start of track record

- **Warmup is panel-relative and post-trim:** `compute_valid_start_date`
  requires `(max(tmom_months, sma_months) + 2) × 21` ≈ 294 daily observations
  for every one of the 8 tickers, and `run()` strips the panel via
  `strip_until_all_tickers_valid` before any signal is computed — so the
  12-month momentum and 10-month SMA warmup windows are measured from the
  **trimmed** panel, not from full history (no pre-trim reach-back, unlike
  PAA). The binding constraint in practice is MTUM (inception May 2013).
- Declared class-level warmup: `min_history_months = 14`.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. The full monthly weight matrix is
  recomputed every month-end; holdings change only when signals change.
- **Execution lag — CODE BEHAVIOR (flag, §12.2):** `run_daily_direct` returns
  B already shifted one trading day (`monthly_weights` ffill'd onto the
  daily index, then `.shift(1)`): B[d] = weights decided at the latest
  signal month-end **strictly before** d. The runner's `_portfolio_returns`
  then applies its OWN `.shift(1)`. **Net effect in the library path:
  positions decided at month-end T go live two trading days later (T+2),**
  not T+1. This is the pre-Convention-A pattern (cf. the rvolshifter #143
  fix); the docstring's "positions applied to the NEXT month" remains
  approximately true at monthly granularity.

## 9. Panel contract

Does **not** override `Algo.prepare_panel`. Relies on the runner's default
contract: trim to the common valid period (drop rows where any of the 8
tickers is NaN) before `run()` is called. `run()` additionally calls
`strip_until_all_tickers_valid`. It does **not** self-load any data panel —
all prices come from the runner's Yahoo panel (`DATA_SOURCES["yahoo"]`).

## 10. Reference results (for validation, not for fitting)

Docstring validation (Oct 2026), **mode not labeled in the docstring** —
almost certainly `raa_balanced` given the 51y card comparison, but the
docstring does not say so; re-run per mode before quoting:

- Ours: **4.90% CAGR / 0.74 Sharpe / −11.2% MaxDD (2014-06-17 → 2026-10-08)**
  vs PortfolioDB balanced card 9.65% / 0.75 / −12.0% (51y).
  Trailing 1Y: ours +19.6% (to Aug-2026) vs published +20.5%;
  YTD +14.3% vs +15.3%.

## 11. Known deviations from the paper / write-up

None material — implemented verbatim from the PortfolioDB
`alpha_architect.py` (MA `>=`, TMOM strict `>`, missing signals defensive).

## 12. Honest ambiguity flags

1. **Validation mode unlabeled:** the docstring's 4.90%/0.74/−11.2%
   figures do not state which mode produced them. Treat as unattributed
   until re-run per mode.
2. **Double execution lag:** the code shifts B by one trading day inside
   `run_daily_direct`, and the runner shifts again (`_portfolio_returns`
   applies `B.shift(1)`). Follow the code: in the library path, execution
   is effectively T+2. The standalone `__main__` validation does the same
   double shift (`(res.B.shift(1) * ...)`), so the §10 figures reflect T+2
   as well.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for the 8 tickers
M = last row of P in each calendar month            # last trading days
for each signal date T in M (after trim/warmup):
    for each fund a in [MTUM, IWD, EFV, EFA, VNQ, DBC, IEF]:
        r12a   = C_a(T)/C_a(T-12mo) - 1             # NaN if insufficient history
        r12bil = C_BIL(T)/C_BIL(T-12mo) - 1
        tmom = r12a > r12bil          # strict; False if either NaN
        ma   = C_a(T) >= mean(last 10 month-ends incl. T)   # False if NaN
        n = tmom + ma
        w[a]   = base[a]        if n == 2
        w[a]   = base[a]/2, w[BIL] += base[a]/2   if n == 1
        w[BIL] += base[a]       if n == 0
    assert sum(w) == 1.0 (tol 1e-10)
    emit w for signal date T
# daily: ffill monthly weights onto trading days, shift 1 trading day
# (runner applies a second shift(1) — see §8/§12.2)
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
