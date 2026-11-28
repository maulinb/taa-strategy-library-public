# Implementation Spec — Volatility-Managed Portfolios & Volatility-Targeted Leverage

**File:** `strategy_volmanaged.py` (class `VolatilityManaged`)
**Source:** (1) Moreira & Muir (2017), "Volatility-Managed Portfolios",
Journal of Finance 72(4) — the `moreiramuir` / `moreiramuir_uncapped`
modes; (2) Avellaneda & Lee (2010), "Statistical Arbitrage in the U.S.
Equities Market", Quantitative Finance — the `voltax_diagnostic` mode's
LETF volatility-tax framework; (3) practitioner volatility-targeted
leverage (Alpha Architect / Quantpedia / return-stacking literature) —
the `voltarget_25`, `voltarget_20_vix`, `vix_gated_upro` modes.
**Replication status:** verified replication of the M&M monthly formula
on the code path (vol matches by construction); Sharpe-gain finding does
NOT replicate on 2000–2026 (consistent with Cederburg et al. 2020 OOS
failure). Note this is a DIFFERENT file from `strategy_vmm.py` (which
implements Moreira–Muir on ^GSPC); see that spec.
**Spec scope:** the `VolatilityManaged` implementation and its 6 modes.

## 1. Modes

| Mode | Rule | Tickers (`MODE_PARAMS`) |
|---|---|---|
| `moreiramuir` | M&M (2017) paper spec: `w = c/σ²`, **2x cap**, remainder BIL | SPY, BIL |
| `moreiramuir_uncapped` | Same, **no leverage cap** (exact paper spec) | SPY, BIL |
| `voltax_diagnostic` | Static 100% SSO buy-and-hold; reports theoretical vs realized volatility tax (Avellaneda & Lee) | SSO, UPRO, SPY, BIL |
| `vix_gated_upro` | Hold UPRO iff 21d realized vol < 25% ann., else BIL | SSO, UPRO, SPY, BIL |
| `voltarget_25` | Leverage = 25% / 21d realized vol, clipped [0, 3]x on SPY, remainder BIL | SPY, BIL |
| `voltarget_20_vix` | Same with 20% target; VIX > 30 → 100% cash | SPY, BIL, ^VIX |

**Registry structure (QUIRK):** tickers live in a separate `MODE_PARAMS`
dict (mode → `{"tickers": [...], "roles": {...}}`), NOT in
`MODE_REGISTRY` — `MODE_REGISTRY` maps mode → class only. `__init__`
reads `MODE_PARAMS[mode]["tickers"]` / `["roles"]`. The per-algorithm
ticker-role convention is honored via the `roles` dict; logic never uses
ticker literals.

## 2. Universe (exact tickers and roles)

| Mode | Roles |
|---|---|
| moreiramuir / moreiramuir_uncapped | `risk: SPY`, `cash: BIL` |
| voltax_diagnostic / vix_gated_upro | `risk: SPY`, `cash: BIL`, `lev2: SSO`, `lev3: UPRO` |
| voltarget_25 | `risk: SPY`, `cash: BIL` |
| voltarget_20_vix | `risk: SPY`, `cash: BIL`, `vol: ^VIX` |

`^VIX` is signal-only (voltarget_20_vix); UPRO/SSO are the leveraged
legs; SPY/BIL the core pair. No `required_tickers()` method is defined;
discovery uses `DATA_SOURCES` (yahoo: `BIL, SPY, SSO, UPRO, ^VIX`).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes (yfinance). All signals from closes
  through day t.
- **Month-ends:** the last row with any valid data in each calendar
  month (`groupby(period).tail(1)` on the notna-filtered frame) — actual
  last trading days, not calendar month-ends.
- **Realized variance:** `_realized_var` = 21-day rolling `var(ddof=1)`
  of daily returns × 252 (annualized); `_realized_vol` = its sqrt.
- **`_mm_weights` uses MONTHLY excess returns:** `f_daily = SPY_rets −
  BIL_rets` (daily simple); `f_monthly` compounded per calendar month;
  `rv_monthly` = variance of daily excess returns within the month
  (ddof=1) × 252 — note this is the *monthly-window* realized variance
  of daily excess returns (paper convention), NOT the 21-day rolling
  series used by the voltarget modes.
- **Full-sample calibration (ex-post):** `c = std(f_m) / std(g)` with
  `g = f_{t+1}/σ²_t` (lagged RV), `ddof` = pandas default (ddof=1) in
  this file — the paper's `Var(managed) = Var(unmanaged)` calibration,
  not tradable. (Contrast `strategy_vmm.py`, which uses ddof=0.)
- Runner default panel contract (no `prepare_panel` override).

## 4. Signal computation (per month-end T)

**moreiramuir / moreiramuir_uncapped:**
`w(T) = c / σ²_T` where `σ²_T` = realized variance of daily excess
(SPY−BIL) returns in month T (`replace(0, NaN)` guards division by
zero). Cap: `moreiramuir` clips to ≤ 2.0 (documented deviation from the
paper's unconstrained spec); `moreiramuir_uncapped` has no cap.
Reindexed to all month-ends, missing → 0.0. The stored weight at
month-end T uses month T's variance and, via ffill + runner shift, is
applied through month T+1 — the paper's `f^σ_{t+1} = (c/σ²_t)·f_{t+1}`.
**No extra shift is applied in the code** (comment documents this).

**voltax_diagnostic:** no signal — 100% SSO (`lev2`) every month-end.
Metadata: `res.voltax_theoretical` = mean of
`−0.5·2·1·σ²` with σ² = 63-day rolling variance of SPY × 252
(annualized); `res.voltax_realized` = mean of (SSO − 2×SPY) daily
returns × 252.

**vix_gated_upro:** `rv_me(T)` = 21d annualized realized vol of SPY at
month-end; if `rv_me < 0.25` → 100% UPRO (`lev3`), else 100% BIL.
Strict `<`.

**voltarget_25 / voltarget_20_vix:** `target` = 0.25 or 0.20;
`lev = target / max(rv_me, 1e-6)`, clipped to [0, 3.0]. For
`voltarget_20_vix` only: if `^VIX` month-end close > 30 → 100% cash
(the gate checks `"vix" in self.mode`, a substring test that is true
only for `voltarget_20_vix`). Weights: `w_risk = lev`,
`w_cash = max(0, 1 − lev)` — the cash leg never goes negative, so
leverage > 1x is represented as SPY weight > 1 with zero cash weight
(no explicit borrow leg in B).

## 5. Portfolio construction (per month-end T)

- moreiramuir(_uncapped): `B[SPY] = w`, `B[BIL] = 1 − w`. Leverage is
  represented as SPY weight > 1 with **negative BIL weight** (1 − w < 0)
  — a synthetic borrow. (Contrast voltarget modes, which floor cash at
  0.)
- voltax_diagnostic: 100% SSO.
- vix_gated_upro: 100% UPRO or 100% BIL.
- voltarget_*: `w_SPY = lev` (0–3), `w_BIL = max(0, 1−lev)`.
- Pre-signal month-ends (NaN RV) carry 0.0 weights (Bm starts as zeros;
  `_mm_weights` reindexes missing → 0.0).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| vix_gated_upro `rv == 0.25` exactly | BIL (strict `<`) |
| voltarget_20_vix `VIX == 30` exactly | No gate (strict `>`) → vol-target weight |
| M&M weight exactly at cap | Clipped to 2.0 (capped mode) |
| VIX-gate substring check | `"vix" in mode` — true only for `voltarget_20_vix` |
| Cash floor (voltarget) | `max(0, 1−lev)` — never negative; M&M instead allows negative BIL |

## 7. No additional gate

No recession gate. (`voltarget_20_vix`'s VIX > 30 → cash rule is part
of the mode's signal, §4.)

## 8. Warmup, validity, and start of track record

- The M&M modes need ≥ 1 month of daily excess returns for the first RV
  (21-day rolling vol needs 21 daily obs; monthly RV needs the month's
  daily returns). `_mm_weights` aligns on the intersection of valid
  `f_m` and `rv_m`.
- voltarget/vix_gated modes need 21 trading days for the first RV.
- `init_weights` returns all-zeros (required by the `Algo.weights()`
  runner path; "uninvested until first signal fires").
- `main()` trims the equity to the first date with a nonzero allocation
  before computing stats.

## 9. Rebalance schedule and execution timing

- **Frequency:** monthly for all modes (Bm is month-end-indexed;
  forward-filled to daily with `reindex(combined).ffill()` — constant
  weights within the month).
- **Signal → execution:** Convention A — B is decision-date; the
  runner's `B.shift(1)` executes from the next trading day. The code
  does NOT pre-shift (`main()` uses `res.B.shift(1)` explicitly).
- `X_d` = daily gross returns (`pct_change + 1`, NaN→1.0).
- Library entry point is **`run_daily_direct`** (there is no `run()`
  override; `main()` calls `run_daily_direct(px)` directly).

## 10. Worked example

moreiramuir, month-end T: 21d excess-return variance for month T gives
`σ²_T = 0.04` (20% vol); full-sample `c = 0.02`.

- `w = 0.02/0.04 = 0.50` → 50% SPY / 50% BIL for month T+1.
- Calm month `σ²_T = 0.008` → `w = 2.5` → clipped to **2.0** → 200% SPY /
  −100% BIL (synthetic borrow) for the next month.

voltarget_25, month-end T: 21d SPY realized vol = 10% → `lev =
0.25/0.10 = 2.5` → 250% SPY / 0% BIL.

## 11. Reference results (for validation, not for fitting)

Re-run 2026-10-12, Convention A t+1, yfinance daily,
2000-01-31 → 2026-10-12 (from the SOURCE block):

- `moreiramuir` (2x cap): **7.06% CAGR / 0.58 Sharpe / −22.33% MaxDD**.
- `moreiramuir_uncapped` (paper spec): **7.37% / 0.46 / −42.22%**.

FLAG — superseded figures, do not quote: the older line
"5.66%/0.45/−38.06% (daily impl, 2000-2026)" that still appears in the
WHEN IT WORKS section was the **t+2 double-lag path** (internal shift +
runner shift); the SOURCE block itself marks it superseded. The current
baseline is the 7.06%/0.58/−22.33% pair above.

Validation verdict (docstring): exact monthly formula validates the vol
match by construction, but **no Sharpe gain on 2000–2026** (0.58 vs SPY
~0.55; the docstring's PAPER-UNIQUE and INTUITION sections variously
write 0.64→0.64 / 13.25%=13.25% / 15.52%=15.52% — **internally
inconsistent figures, flagged**) vs the paper's 0.53→0.71 on
1926–2015; consistent with Cederburg et al. (2020) OOS failure.

## 12. Known deviations from the paper / assumptions

Per docstring ASSUMPTIONS A1–A5:
1. Paper spec: `f^σ_{t+1} = (c/σ²_t)·f_{t+1}`, f = monthly excess
   (SPY−BIL).
2. `σ²_t` = realized variance of daily excess returns in month t.
3. `c = σ(f)/σ(f/σ²)` so `Var(managed) = Var(unmanaged)` (full-sample,
   ex-post).
4. Implementation correct; the edge does not replicate OOS on
   2000–2026.
5. Daily implementation approximates monthly via constant intra-month
   weights.
6. Practical 2x cap on `moreiramuir` (deviation); uncapped mode is the
   paper spec.

## 13. Pseudocode

```
INPUT: daily closes per MODE_PARAMS tickers
month_ends = last valid trading day of each calendar month
rets = daily simple returns
# M&M modes:
f_daily = rets[SPY] − rets[BIL]
f_m = compounded monthly excess returns;  σ²_m = var(f_daily in month m, ddof=1) × 252
c = std(f_m)/std(f_m.shift(−1)/σ²_m)          # full-sample, ddof=1 here
w(T) = c/σ²_T;  cap 2.0 (moreiramuir) or uncapped; NaN → 0
Bm[T, SPY] = w(T);  Bm[T, BIL] = 1 − w(T)
# vix_gated_upro:
Bm[T] = 100% UPRO if 21d ann. SPY vol(T) < 0.25 else 100% BIL
# voltarget_25 / voltarget_20_vix:
lev = clip(target / max(21d SPY vol(T), 1e-6), 0, 3)
if mode == voltarget_20_vix and VIX(T) > 30: Bm[T] = 100% BIL
else: Bm[T, SPY] = lev; Bm[T, BIL] = max(0, 1 − lev)
# voltax_diagnostic: Bm[T, SSO] = 1.0 every month
# B is monthly decision-date; ffill to daily; execution t+1 via runner's B.shift(1)
portfolio daily return: r(d) = Σ_i B_i(d−1) × (X_i(d) − 1)
```

**CODE QUIRKS (as-is):**
- `_mm_weights` builds its own `month_ends` from `spy_rets.dropna()`
  while `run_daily_direct` builds another from the full panel — two
  independent month-end calendars that could disagree if SPY's
  missingness differs from other tickers'; aligned by reindexing.
- `f_monthly.index = month_ends[:len(f_monthly)]` is positional
  alignment — correct only if the groupby month count equals the
  month-end count (holds for complete panels).
- Leverage representation is INCONSISTENT across modes: M&M allows
  negative BIL (borrow), voltarget floors cash at 0.
- `voltax_diagnostic` holds 100% SSO, i.e. the 2x LETF itself — the
  docstring's "static 2x SSO" means the 2x fund, not 200% weight.
