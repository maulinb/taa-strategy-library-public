# Implementation Spec — Margrabe Best-of-Two Dynamic Allocation (Ardia et al. 2022)

**File:** `strategy_margrabe.py` (class `MargrabeBestOfTwo`)
**Source:** Ardia, Boudt, Hartmann & Nguyen (2022), "Margrabe Best-of-Two
Dynamic Allocation," *International Review of Financial Analysis*,
vol. 81 (https://ideas.repec.org/a/eee/finana/v81y2022ics105752191830190x.html).
**Replication status:** labeled reconstruction (the paper's exact
calibration choices for vol/correlation windows are not fully specified;
ours are documented below as OUR SPEC).
**Spec scope:** the `MargrabeBestOfTwo` class and its 3 registry modes.
`MARGRABE_MODE_REGISTRY` is aliased as module-level `MODE_REGISTRY`; both
names refer to the same dict.

## 1. Modes

| Mode | Risky leg (`tickers["risky"]`) | Safe leg (`tickers["safe"]`) |
|---|---|---|
| `margrabe_spy_tlt` | SPY | TLT |
| `margrabe_spy_agg` | SPY | AGG |
| `margrabe_vnq_spy` | VNQ | SPY |

**Registry entries carry `tickers`, `label`, `citation`.** Ticker roles are
named: `tickers["risky"]` is the risky asset, `tickers["safe"]` the safe
asset (`self.risky, self.safe = tickers["risky"], tickers["safe"]`).

Plus 2 labeled low-drawdown extension modes (Nov 25, 2026; audit §3) —
NEW modes only, originals untouched (`margrabe_vnq_spy` is not extended
in this batch):

| Mode | Proxy chain | Seam | Label |
|---|---|---|---|
| `margrabe_spy_tlt_ext` | TLT ← VUSTX | 2002-07-30 | SPLICE (same 20y+ Treasury index) |
| `margrabe_spy_agg_ext` | AGG ← VBMFX | 2003-09-29 | SPLICE (same Bloomberg US Aggregate index) |

Same parameters as their base modes. The `_ext` modes are NOT
auto-twinned with `_sahm` — they are added after the Sahm loop in the
file. Measured overlap costs (audit §3.2): VUSTX vs TLT +0.06pp/yr,
VBMFX vs AGG −0.01pp/yr. The VNQ panel artifact (never held by either
mode) is dropped by the `_ext` panel scoping. Earliest track start
1994-03-25 (runner-verified §10a).

## 2. Universe (exact tickers and roles)

Per mode, the traded universe is exactly the two tickers of `tickers`
(`self.investable = [risky, safe]`). Declared in
`DATA_SOURCES["yahoo"]`: AGG, SPY, TLT, VNQ.

The strategy replicates the Margrabe (1978) European option to exchange
one asset for the other at year-end — **no options are traded**; the
Margrabe exchange-option delta N(d1) is used as a closed-form
position-sizing rule.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes for the mode's pair.
- **Signal calendar:** month-end closes = last trading day of each
  calendar month (`groupby(index.to_period("M")).tail(1)` on rows with
  any valid data).
- **Vol/correlation inputs:** 60-trading-day rolling window of daily
  returns **ending at the signal date** (`.loc[:date].iloc[-60:]`, OUR
  SPEC), annualized with √252. No lookahead: only data through the
  signal date enters d1.
- **Relative performance:** measured from the yearly anchor (below)
  through the signal date's closes.

## 4. Signal computation (per month-end T)

Constants: `VOL_WINDOW_D = 60`, `TAU_FLOOR = 0.02` (~5 trading days),
`ANN = 252.0`, d1 clamp ±6.0, var floor 1e-10, denom floor 1e-10.

**Step 1 — yearly anchor.** The most recent December month-end ≤ T; if
none exists in T's calendar year, the prior year's December month-end.
If no anchor exists at all → weights 50/50 (pre-start).

**Step 2 — relative performance since anchor.**
`R = (S1_T / S1_anchor) / (S2_T / S2_anchor)` (risky gross return since
anchor divided by safe gross return since anchor). If any of the four
prices is ≤ 0 or NaN → 50/50.

**Step 3 — vol/correlation (OUR SPEC).** From the trailing 60 trading
days of daily returns ending at T: `v1`, `v2` = annualized stdevs
(need ≥ 30 observations, else 50/50); `rho` = correlation (NaN → 0.0).
`var = v1² + v2² − 2·rho·v1·v2`; `sig = sqrt(max(var, 1e-10))`.

**Step 4 — time to year-end.** `tau = (trading days in (T, Dec 31 of
T's year]) / 252`, floored at `TAU_FLOOR = 0.02`.

**Step 5 — Margrabe delta.** `denom = sig·sqrt(tau)`; if `denom <
1e-10` or `R ≤ 0` → 50/50. Else `d1 = (ln(R) + 0.5·var·tau) / denom`,
clamped to [−6, 6]; `w_risky = N(d1)` (standard normal CDF via `erf` —
no scipy dependency); `w_safe = 1 − w_risky`.

Intuition encoded: identical relative performance produces a bigger
tilt in January than in November (tau decay); high vol or high
correlation dampens the tilt (sig in the denominator).

## 5. Portfolio construction

- `B.loc[T, risky] = w1`, `B.loc[T, safe] = 1 − w1` — weights sum to
  1.0 by construction. Long-only (N(d1) ∈ (0,1)); fully invested, no
  cash, no leverage.
- At each year-end the pair conceptually resets: the anchor rolls to
  the new December month-end, so the relative-performance race restarts
  (the delta then re-tilts intra-year on the monthly cadence).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| No December anchor in history | 50/50 (pre-start) |
| Non-positive or missing anchor/signal price | 50/50 |
| Fewer than 30 daily-return obs in the 60-day window | 50/50 |
| `denom < 1e-10` or `R ≤ 0` | 50/50 |
| NaN correlation | `rho = 0.0` |
| d1 numerical safety | Clamped to [−6, 6] before N(·) |

## 7. Warmup, validity, start of track record, and panel contract

- `min_history_months = 6` (class-level).
- **Binding constraint:** `compute_valid_start_date` — needs a December
  anchor plus `VOL_WINDOW_D` (60) trading days plus 22 (~1 month of
  signals): `start = px.index[anchor_idx + 60 + 22]`.
  - *Reviewer note:* the code comment says "snap forward to a month-end"
    but the code takes `px.index[start_pos]` verbatim — a trading day,
    not a month-end. Comment/code mismatch; harmless (the daily panel is
    just sliced there).
- **Panel contract:** the strategy does **not** override
  `Algo.prepare_panel` → the **default** applies: runner trims the
  panel to the common valid period (`dropna(how="any")`). `run(S)`
  additionally calls `strip_until_all_tickers_valid(S)` (which keys off
  `S.columns`) — redundant under the runner, load-bearing when `run()`
  is called standalone (as `main()` does).

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. Weights recomputed at each month-end;
  the anchor resets annually (December).
- **Signal → execution (Convention A):** `B[t]` = weights decided at
  month-end close t; the runner applies the single execution shift
  `B.shift(1)` — no internal shift in the strategy.

## 9. Costs

- No transaction-cost term in the code. Reported figures are **gross of
  costs** (monthly two-asset rotation; turnover from delta whipsaw is
  unmodeled).

## 10. Reference results (for validation, not for fitting)

Smoke validation on local `taa_prices` (undated; `python
strategy_margrabe.py`), dynamic vs static 50/50:

| Mode | Dynamic | Static 50/50 |
|---|---|---|
| `margrabe_spy_tlt` | 9.94% / 0.98 / −27.73% | 8.23% / 0.92 / −28.50% |
| `margrabe_spy_agg` | 9.10% / 0.98 / −21.20% | 7.33% / 0.84 / −28.68% |
| `margrabe_vnq_spy` | 9.12% / 0.45 / −65.43% | 9.62% / 0.49 / −62.09% |

(CAGR / Sharpe / MaxDD.) The dynamic wins on all three metrics for the
two bond-equity pairs; no edge for VNQ/SPY — high REIT/equity
correlation collapses the exchange-option value, exactly as the formula
predicts (σ² → 0 as ρ → 1). **Not yet validated against the paper's
published figures** (paper Table 2 is a 3-month COVID window, not a
long-horizon table). The smoke figures are undated — **re-run before
quoting**.

Drawdown anatomy (observed, local backtest; see file docstring): 2022
joint selloff (−27.7% SPY/TLT: delta slow to collapse because elevated
vol dampens d1 — the formula protects against DIVERGENT legs, not
correlated drawdowns); GFC 2008 (−20.7% SPY/AGG: textbook success, delta
fell to ~12% risky at the trough).

### 10a. Extension modes (runner-trial verified Nov 25, 2026)

MaxDD is daily-basis unless stated; the monthly-basis figure follows in
parentheses. All figures total-return legs, window ends 2026-11-23.
Overlap window reproduces the original to the digit for both modes
(max|equity-ratio − 1| ≈ 1e-15).

- `margrabe_spy_tlt_ext`: **10.27% / 0.90 / −27.74% (−26.78% monthly)**
  (1994-03-25 → 2026-11-23). Proxy chain TLT←VUSTX (SPLICE, seam
  2002-07-30).
- `margrabe_spy_agg_ext`: **9.87% / 0.93 / −21.38% (−19.46% monthly)**
  (1994-03-25 → 2026-11-23). Proxy chain AGG←VBMFX (SPLICE, seam
  2003-09-29).

## 11. Known deviations from the paper

- **[D1]** Universe: 2-ETF pairs instead of the paper's ~400 S&P 500
  stocks.
- **[D2]** `rho` is the rolling risky-vs-safe correlation (NaN → 0.0);
  the paper's rho is a per-day minimum-return parameter — different
  quantity, same name.
- **[D3]** Walk-forward monthly (paper: one 3-month train / 3-month
  test split, Feb–May 2020 → May–Aug 2020).
- **[D4]** Model 6 MILP (minimum 5% allocation via binary variables)
  documented but not implemented — no MILP solver in the environment.
- **OUR SPEC:** 60-trading-day vol/correlation window; tau floored at
  0.02; N(d1) via erf.
- The paper evaluates bond-equity, real-estate-equity, and world-vs-EM
  pairs; our modes cover SPY/TLT, SPY/AGG, VNQ/SPY.

## 12. Pseudocode

```
INPUT: daily closes for pair (risky, safe); constants VOL=60, TAU_FLOOR=0.02
M = last trading day of each calendar month
for each month-end T in M:
    anchor = most recent December month-end <= T (else prior year's December)
    if no anchor: w = (0.5, 0.5); continue
    R = (P_risky(T)/P_risky(anchor)) / (P_safe(T)/P_safe(anchor))
    if any price <= 0 or NaN: w = (0.5, 0.5); continue
    hist = last 60 trading days of daily returns ending at T
    if len(hist) < 30: w = (0.5, 0.5); continue
    v1, v2 = annualized stdevs; rho = correlation (NaN -> 0)
    var = v1^2 + v2^2 - 2*rho*v1*v2; sig = sqrt(max(var, 1e-10))
    tau = max(trading days in (T, Dec31] / 252, 0.02)
    denom = sig * sqrt(tau)
    if denom < 1e-10 or R <= 0: w = (0.5, 0.5); continue
    d1 = clamp((ln(R) + 0.5*var*tau) / denom, -6, 6)
    w_risky = N(d1); w_safe = 1 - w_risky
    emit (w_risky, w_safe) as decision-date weights for T
# runner applies B.shift(1): month-end-T weights effective from next trading day
```

**Maintenance note for AI agents:** modifying logic/thresholds/universe/
rebalance/data MUST update the matching docstring sections in
`strategy_margrabe.py`; stale docs are worse than no docs — mark "needs
review" over wrong.
