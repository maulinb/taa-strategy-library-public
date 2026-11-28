# Implementation Spec — González & Guevara Tactical Allocation (Macro + Momentum)

**File:** `strategy_gonzalez.py` (class `GonzalezTAA`)
**Source:** Julián González & Franco Guevara (2025), "Beating Buy & Hold:
A Tactical Allocation Model Built on Macroeconomic Signals and Momentum,"
LinkedIn Pulse, Apr 24, 2025; recession composite from Michaillat & Saez
(2024), "A New Keynesian Model of Unemployment."
**Replication status:** verified replication.
**Spec scope:** the `GonzalezTAA` class and its 3 registry modes. Each mode
takes a `universe="spy"|"qqq"` keyword (via `from_registry`) selecting the
equity leg; the registry default is SPY.

## 1. Modes

| Mode | Momentum window | Macro? | Recession threshold |
|---|---|---|---|
| `gonzalez_sharpe` | 9-month SMA | Yes | 0.30 (article Sharpe/Sortino/MaxReturn-optimal) |
| `gonzalez_calmar` | 10-month SMA | No (momentum only) | N/A (`threshold=None`) |
| `gonzalez_confirmed` | 9-month SMA | Yes | 0.80 ("confirmed recession" variant) |

All modes: binary monthly 100% equity / 100% cash.

## 2. Universe (exact tickers and roles)

| Role | Ticker |
|---|---|
| `equity` | SPY by default; **QQQ** when `from_registry(mode, universe="qqq")` |
| `cash` | BIL |

`self.investable = sorted({equity, cash})`. The `from_registry` override
rewrites the `tickers["equity"]` entry — the registry's `"tickers"` dict
itself always lists SPY. If either ticker is missing from the price
panel, `compute_valid_start_date` raises `ValueError`.

Macro series (not price tickers): `UNRATE`, `PAYEMS` from
`data/fred_cache.csv`; JOLTS openings from `data/jtsjol.csv`
(`ensure_cache`).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes; month-end closes via
  `groupby(index.to_period("M")).tail(1)` (actual last trading day).
- **Macro:** monthly UNRATE, PAYEMS, JOLTS openings (JTSJOL).
- **Reporting lag (no lookahead):** the Michaillat–Saez composite carries
  a uniform **2-month lag** — the signal at month-end T uses macro data
  through month T−2. (Implementation: `.shift(2)` on the month-start
  index, then re-indexed to calendar month-ends.) JOLTS history starts
  Dec 2000, so with the 12-month lookback + 2-month lag the macro modes
  start ~Mar 2002.
- The composite is `ffill`ed onto the price month-end index; leading
  NaNs compare False (stay invested), never True.

## 4. Signal computation (per signal month-end T)

**Signal 1 — momentum:** `sma = equity.rolling(mom_months).mean()` on
month-end closes (price only, signal month included).
`has_momentum = close(T) > sma(T)` — strict `>`. NaN SMA (warmup) →
month skipped.

**Signal 2 — Michaillat–Saez recession composite:**

```
unemp_sub = 3m MA(UNRATE) − 12m min(UNRATE)          # Sahm-rule construction
vac_rate  = JTSJOL / (PAYEMS + JTSJOL) × 100         # BLS vacancy-rate definition
vac_sub   = 12m max(vac_rate) − 3m MA(vac_rate)
composite = min(unemp_sub, vac_sub)                  # row-wise minimum
composite_lagged = composite.shift(2)                # 2-month reporting lag
recession_risk(T) = composite_lagged(T) > threshold   # strict >
```

The composite is only defined when BOTH sub-signals are non-NaN (no
NaN-skipping); before JOLTS exists it is NaN. (Fallback noted in code:
if PAYEMS is absent from the FRED cache, a pseudo-rate from openings is
used — labeled in code; the primary path uses the BLS definition.)

**Combined rule (macro evaluated first):**

- Macro modes: exit to 100% BIL **only if** `recession_risk(T)` is True
  **AND** `has_momentum(T)` is False; otherwise 100% equity.
- `gonzalez_calmar` (no macro): 100% BIL iff `not has_momentum(T)`,
  else 100% equity.

## 5. Portfolio construction

- Binary: exactly one of `{equity: 1.0}` or `{cash: 1.0}` on every live
  month-end. Monthly weights start as a 0.0 frame; warmup months stay 0.
- Weight invariant: monthly weights sum to exactly 1.0 on active months
  (asserted to 1e-10; violation raises `RuntimeError`); the same check is
  repeated on the daily forward-filled frame.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Momentum | Strict `close > SMA`; equality stays defensive |
| Recession trigger | Strict `composite > threshold`; equality stays invested |
| Missing composite (NaN) | `False` → stays invested (never defaults defensive) |
| Combined rule | Macro first; momentum breaks the tie (invested unless both fire) |
| Calmar mode | Momentum only; macro column forced `False` |

## 7. Warmup, validity, and start of track record

- `min_history_months = mom_months + 1`.
- `compute_valid_start_date`: `need = mom_months + 1` non-NaN month-end
  observations per price ticker; start = max over tickers. For macro
  modes, start is additionally pushed to the first valid (non-NaN)
  lagged composite date if later.
- The reported track record starts at the first date with non-zero
  weights on the trimmed index.

## 8. Panel contract (Oct 18, 2026)

**DEFAULT panel contract** — the class does not override
`Algo.prepare_panel`. The runner pre-trims the panel to the common valid
period (drop rows where any ticker is NaN) before `run()` is invoked;
`run()` additionally calls `strip_until_all_tickers_valid`. The macro
composite is loaded from its own cache files and is unaffected by the
panel trim.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly; the binary position is re-decided
  every month-end.
- **Convention A (no lookahead):** `B[t]` holds the weights decided at
  month-end t with **no inner shift**; the runner applies the single
  one-trading-day execution lag (`B.shift(1)`). (This is the library
  standard and is economically equivalent to the article's "decide on the
  first trading day of the month.")
- Between signals, weights are held constant (forward-filled) daily.
- **Costs:** none modeled (article window: "no transaction costs").

## 10. Worked example

Mode `gonzalez_sharpe`, universe SPY, at month-end T: SPY close = 5,200;
9-month SMA = 5,050 → `has_momentum = True`. Lagged MS composite = 0.42
> 0.30 → `recession_risk = True`. Combined: macro fires but momentum is
present → **100% SPY** (stays invested). If SPY close had been 4,950
(< SMA) with the same composite → **100% BIL**.

## 11. Reference results (for validation, not for fitting)

From the module docstring (article window 2002–2024, no costs):

- Ours: **12.19% CAGR / 0.78 Sharpe / −33.72% MaxDD**
- Article (S&P Sharpe config): 12.09% / 0.70 / −23.93%
  (vs 9.53% / 0.43 / −50.80% buy-hold).
- Article QQQ Sharpe config: 15.98% / 0.78 / −32.58%.
- CAGR/Sharpe replicate; the MaxDD gap is a COVID 2-month-lag artifact.
- Article table inconsistency (documented, not resolved): QQQ Calmar
  0.63 vs 0.50 across the article's tables.

## 12. Known deviations from the article

1. **[A1] Vacancy rate:** JOLTS publishes openings as a level; we compute
   `rate = JTSJOL / (PAYEMS + JTSJOL) × 100` (standard BLS definition).
2. **[A2] Reporting lag:** uniform 2-month lag on the composite; the
   article notes 1m (unemployment) / 2m (JOLTS) structural lag — ours is
   the conservative uniform choice.
3. **[A3] Timing:** the article decides on the first trading day of the
   month; we use month-end signals applied to the next month
   (runner `B.shift(1)`) — economically equivalent.
4. **[A4] Momentum** uses month-end closes (price only), matching the
   article's "index closing price."

## 13. Pseudocode

```
INPUT: daily price panel P for {equity, cash} (runner pre-trimmed — §8);
       monthly UNRATE, PAYEMS, JTSJOL from local caches
M = last trading day of each calendar month in P
sma = equity closes.rolling(mom_months).mean()          # signal month included
has_mom(T) = close(T) > sma(T)
composite = min(3mMA(UNRATE) − 12mMIN(UNRATE),
                12mMAX(vac_rate) − 3mMA(vac_rate)).shift(2)   # 2-month lag
rec(T) = composite(T) > threshold                        # macro modes only
for each month-end T in M:
    if sma(T) is NaN:  emit zero weights; continue
    if use_macro:
        w = {cash: 1.0} if (rec(T) and not has_mom(T)) else {equity: 1.0}
    else:
        w = {cash: 1.0} if not has_mom(T) else {equity: 1.0}
    assert sum(w) == 1.0
    emit w for signal date T
start = max(11th... (mom_months+1)th valid month-end per ticker,
            first valid lagged composite)                # macro modes
daily track record from start; B forward-filled daily (Convention A:
runner applies B.shift(1) for the one-trading-day execution lag)
portfolio daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```

**MAINTENANCE NOTE FOR AI AGENTS:** modifying logic/thresholds/universe/
rebalance/data MUST update the matching sections above; stale docs are
worse than no docs; mark "needs review" over wrong.
