# Implementation Spec — Tactical Permanent Portfolio (ReSolve / PortfolioDB)

**File:** `strategy_tacticalpp.py` (class `TacticalPermanentPortfolio`)
**Source:** ReSolve Asset Management (2012), "Adaptive Asset Allocation
primer" (Butler, Philbrick, Gordillo & Asbury), via the PortfolioDB
strategy card
(https://www.portfoliodb.com/portfolios/tactical-permanent-portfolio);
Harry Browne's original Permanent Portfolio ("Fail-Safe Investing").
**Replication status:** labeled reconstruction (rules fully specified
by the PortfolioDB card; risk-parity and vol-scaling details are the
file's labeled assumptions A1–A4).
**Spec scope:** the single registry mode `tacticalpp_standard`.

## 1. Modes

| Mode | Description |
|---|---|
| `tacticalpp_standard` | Tactical Permanent Portfolio: 200-day MA filter + inverse-vol risk parity + 7% vol target + cash remainder |

Per-mode parameters (from `TACTICALPP_MODE_REGISTRY`):

| Parameter | Value |
|---|---|
| `funds` (risk legs) | SPY, IEF, GLD |
| cash (`tickers.cash`) | BIL |
| `ma_days` | 200 |
| `lookback_days` | 60 |
| `vol_target` | 0.07 (7% annualized) |

## 2. Universe (exact tickers and roles)

- **Risk legs:** `SPY` (US stocks), `IEF` (intermediate-term Treasury),
  `GLD` (gold) — from the card's average-allocation table (A1).
- **Cash leg:** `BIL` — always the fallback; never subject to the
  200-day MA filter (A4).
- Full traded universe = the 4 tickers above. If any is missing from
  the panel the code raises `ValueError` (fail loudly).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes from the runner's price panel
  (`run(S)` → `strip_until_all_tickers_valid(S)` → `run_daily_direct`).
- **Signal calendar:** the last trading day of each calendar month
  present in the panel. All computations use data **through the
  decision date only** (rolling 200-day MA, 60-day vol/covariance).
- **Documented 1-day nuance (A4/notes):** the card's signal snapshot
  is the *prior* trading day; the implementation snapshots at month-end
  — a 1-day difference, not modeled separately.

## 4. Signal computation (per month-end decision date T)

1. **200-day MA trend filter:** for each risk leg `a`,
   `MA200_a(T) = mean(P_a over the 200 trading days through T)`.
   `a` survives iff `P_a(T) > MA200_a(T)` (strict; NaN MA → excluded).
2. If no risk leg survives: 100% BIL.
3. **Inverse-volatility risk parity (A2):** `σ_i` = annualized
   60-trading-day daily-return std of each survivor;
   `w_i = (1/σ_i) / Σ(1/σ)`. Zero-vol assets are dropped (σ=0 → NaN →
   dropped; if none left → 100% BIL).
4. **Vol-target scaling (A3):** portfolio vol from the annualized
   60-day covariance of the survivors,
   `σ_p = sqrt(w' Σ w)`. `scale = 1.0` if `σ_p ≤ 0.07` (or `σ_p ≤ 0`),
   else `scale = 0.07 / σ_p`.
5. Risk leg weight = `w_i × scale`; BIL weight = `1 − scale`.

Weights across all 4 tickers sum to exactly 1.0 (asserted to 1e-10 at
both monthly and daily level; violation is a hard `RuntimeError`).

## 5. Portfolio construction (per month-end T)

- Survivors: `w_i × scale` each (inverse-vol weights scaled down to the
  7% vol target).
- BIL: `1 − scale` (the remainder; 100% if no survivors).
- Convention A: `B_m[T]` is the decision at month-end close T;
  forward-filled to daily rows; the runner's single `B.shift(1)`
  applies the one-day execution lag. (Fixed Oct 13 2026: the file used
  to pre-shift, which the runner then shifted a second day.)

## 6. Comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Trend filter | Strict `close > 200d MA`; NaN MA → excluded |
| Risk parity | Inverse-vol over the same 60-day lookback as the vol target (A2) |
| Vol scaling | `scale = min(1, 0.07/σ_p)` via 60-day annualized covariance (A3) |
| No survivors | 100% BIL (A4) |

## 7. Warmup, validity, and start of track record

- Class-level `min_history_months = 14` (runner planning).
- **Internal valid start:** `need = max(200, 60) + 1 = 201` trading
  days; `compute_valid_start_date` returns the latest, across the 4
  assets, of the 201st valid daily observation. The daily track record
  starts there (`px.loc[start_date:]`).
- Month-end weights computed before the start date are still used via
  forward-fill into the first active days (they are cash-heavy by
  construction since the MA has no history — no lookahead, just
  conservative).

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. The book is fully re-formed every
  month-end on the signal schedule, whether or not positions changed.
- **Signal → execution:** decision at month-end close T, effective
  next trading day (Convention A).
- **Between signals:** weights held constant (forward-filled) daily.

## 9. Reference results (for validation, not for fitting)

From the code docstring:

- **Ours:** 6.22% CAGR / 0.96 Sharpe / −12.3% MaxDD
  (2008-03-14 → 2026-10-08).
- **PortfolioDB card:** 8.37% CAGR / 0.57 Sharpe / −11.1% MaxDD
  (57 years; 1Y +9.3%; GFC CAGR +8.4%; avg alloc IEF 45.8% /
  SPY 24.1% / BIL 15.1% / GLD 14.9%).
- 1Y endpoint sensitivity: ours +3.6% (to Sep-2026) vs card +9.3%;
  ours +17.4% to Dec-25, +8.0% to Jun-26.
- Mechanics verified: realized vol 6.48% (the docstring's parenthetical
  is truncated at this point — see §11 note 2).

## 10. Known deviations from the source card

1. **A1:** legs SPY/IEF/GLD + BIL are taken from the card's
   average-allocation table, which lists exactly these four.
2. **A2:** "risk parity" = inverse-volatility, `w ∝ 1/σ`, σ the
   annualized 60-trading-day daily-return std (same lookback as the vol
   target; the card does not specify the risk-parity lookback).
3. **A3:** the 7%-target scaling uses the portfolio's annualized 60-day
   covariance volatility `sqrt(w'Σw)` (the card does not name the
   covariance treatment).
4. **A4:** the 200-day MA filter applies to SPY/IEF/GLD only; BIL is
   always the cash fallback. If no risk asset qualifies, 100% cash.
5. Card signal snapshot = prior trading day; modeled at month-end
   (1-day nuance).

## 11. Notes and ambiguity flags

1. **No module-level `MODE_REGISTRY` alias.** The file defines only
   `TACTICALPP_MODE_REGISTRY` (line 139) and never assigns a plain
   `MODE_REGISTRY`. If the runner discovers modes via a module-level
   `MODE_REGISTRY` name, this file's mode would be invisible to it
   (same pattern as `strategy_tacticalyield.py` and
   `strategy_taylor3day.py`). The CODE governs; a rebuild should either
   add the alias or confirm the runner's actual discovery mechanism.
2. **Truncated docstring:** the validation parenthetical ends
   mid-sentence at "Mechanics verified (realized vol 6.48%," — the
   remainder is missing. Flagged, not filled in.
3. In `_compute_monthly_weights`, assets whose `σ = 0` are dropped
   before weighting; a month where all survivors have zero vol falls
   back to 100% BIL.

## 12. Panel contract

**No `prepare_panel` override.** The strategy consumes the runner's
panel (`run(S)` → `strip_until_all_tickers_valid(S)` →
`run_daily_direct(S_clean)`) and therefore relies on the runner's
default panel contract (trim to the common valid period). It does not
self-load price data (`main()` uses yfinance only for the standalone
validation printout).

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for SPY, IEF, GLD, BIL
start = latest, across the 4 assets, of the 201st valid daily obs
for each month-end T (last trading day of month, data through T):
    survivors = [a in {SPY,IEF,GLD} : close_a(T) > mean(close_a, 200d through T)]
    if none: w = 100% BIL; continue
    sig_i = annualized 60d daily-return std of survivor i
    w_i = (1/sig_i) / sum(1/sig)
    sig_p = sqrt(w' * annualized-60d-cov(w.index) * w)
    scale = 1 if sig_p <= 0.07 else 0.07/sig_p
    w[a] = w_a * scale for survivors; w[BIL] = 1 - scale
    assert sum(w) == 1.0
    emit w (decision at close T; effective next trading day)
```
