# Implementation Spec — Conditional Volatility Targeting (Bongaerts–Kang–van Dijk 2020)

**File:** `strategy_condvol.py` (class `ConditionalVolAlgo`)
**Source:** Bongaerts, D., Kang, X. & van Dijk, M., "Conditional
Volatility Targeting", Financial Analysts Journal 76(4), 2020,
DOI 10.1080/0015198X.2020.1790853 (open PDF: https://repub.eur.nl/pub/130215/).
**Replication status:** implemented per paper with labeled
ETF-translation assumptions (A1–A5); "needs review — no paper-figure
comparison on file."
**Spec scope:** the single mode `condvol`.

## 1. Modes

| Mode | Risky leg | Cash leg | Rule |
|---|---|---|---|
| `condvol` | `SPY` | `BIL` | Previous-month realized vol forecasts next month; target = expanding long-run vol (10y minimum); scale by target/forecast ONLY in extreme low/high vol quintiles; capped at 100% SPY (no leverage) |

Shared parameters:

| Parameter | Value | Source |
|---|---|---|
| `CAP` | 1.0 (no leverage; BIL = 1 − w) | A2 (deliberate; paper's 200% low-state cap NOT implemented) |
| `MIN_DAYS_PER_MONTH` | 15 | A5 |
| `CONDVOL_MIN_MONTHS` | 120 | A3 (paper's 10-year minimum) |
| Vol estimator | Sample std of daily simple returns (ddof=1) | A5 |
| State cutoffs | Expanding 20th/80th percentiles of monthly realized vol, including the signal month | A5 (expanding-quintile reading of the paper) |

## 2. Universe (exact tickers and roles)

| Role | Ticker | Notes |
|---|---|---|
| `risky` (volatility signal asset) | `SPY` | The ONLY series used in signal computation |
| `cash` (volatility-scaled remainder) | `BIL` | Never used in any signal — pure parking column |

`self.tickers = ["SPY", "BIL"]`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes for SPY/BIL from the runner's panel
  (`prices_daily[self.tickers].sort_index().ffill()` — leading NaNs
  stay NaN).
- **Signal calendar:** last trading day of each calendar month.
- **Monthly stats** (`_monthly_stats`, per month-end T, all PIT):
  - `r_m` = SPY daily simple returns within calendar month T (dropna);
    if fewer than 15 → sigma/rv/downside_var = NaN.
  - `sigma(T)` = sample std (ddof=1) of the month's daily returns.
  - `rv(T)` = Σ r² (diagnostic only).
  - `downside_var(T)` = mean of squared below-mean deviations
    (diagnostic only; NaN if < 3 below-mean obs).
  - `sigma_target(T)` = expanding sample std (ddof=1) of ALL SPY daily
    returns up to and including T (A3).
  - `monthly_ret(T)` = month-end price pct change (diagnostic only).
- **Timing note (A4):** the paper drops the last trading day of the
  forecast month so the signal is known a day early; the repo decides at
  the month-end close T and earns from T+1 via `B.shift(1)` — all trading
  days of the signal month, including the last, are used. No return is
  earned on the signal day itself.

## 4. Signal computation (per signal date T)

For each month-end T (index i ≥ 1; i = 0 skipped):
1. `sigma_prev` = sigma(T) — the just-ended month's realized vol
   (forecasts the holding month); `target` = sigma_target(T).
   If either is NaN → no signal (zero row).
2. `history` = all valid monthly sigmas through T (inclusive); if fewer
   than 120 → no signal.
3. `q20` = 20th percentile, `q80` = 80th percentile of `history`.
   - `sigma_prev ≤ q20` → state **low**.
   - `sigma_prev ≥ q80` → state **high**.
   - else → state **medium**.
4. `w_raw = 1.0` if medium, else `target / sigma_prev`.
   `w = clip(w_raw, 0.0, 1.0)`.
5. `B_m[T, SPY] = w`, `B_m[T, BIL] = 1 − w`.

Boundary notes: equality at q20 → "low" (≤ wins the first branch);
equality at q80 → "high". If q20 == q80 (degenerate history), every
observation satisfies the first branch → "low".

## 5. Portfolio construction (per signal date T)

- Medium-vol months are unscaled by construction (w = 1.0 → 100% SPY).
- High-vol months scale down to `target/sigma_prev` (< 1 by
  construction, since sigma_prev ≥ q80 > typical target — though not
  guaranteed; the clip handles it).
- Low-vol months would scale UP to `target/sigma_prev` (> 1) but are
  truncated to 100% SPY by the no-leverage cap — identical to unscaled
  (A2). The paper's 200% low-state leverage is deliberately not
  implemented.
- Daily: `B_sig` = monthly weights forward-filled to daily, trimmed to
  start at the first signal month (`active.idxmax()`); leading zeros
  dropped. `X` = daily gross returns (`pct_change().add(1).fillna(1)`;
  pre-inception BIL returns read as 1.0 = 0%, but weights are zero
  there anyway).
- If no valid monthly signal exists at all → `ValueError`.

## 6. Tie-breaking and edge cases (normative)

| Decision | Rule |
|---|---|
| State boundary | `≤ q20` → low; `≥ q80` → high; first matching branch wins |
| Fewer than 15 daily returns in the month | sigma = NaN → no signal |
| Fewer than 120 monthly sigma obs | No signal (zero row) |
| NaN sigma_prev or target | No signal (zero row) |
| w_raw outside [0, 1] | Clipped; low-state scale-ups truncated to 1.0 |
| No ranking | n/a |

## 7. Gates/filters

- The vol-state classifier IS the mechanism (scale only in extremes).
- No separate regime, momentum, or drawdown filter.

## 8. Warmup, validity, and start of track record

- Warmup = 120 valid monthly realized-vol observations + the expanding
  target. On the full panel (SPY from 1993) the first signal is
  ~2002-12/2003-01.
- The daily frame starts at the first signal month; leading zero rows
  are dropped inside `run_daily_direct`.
- **Panel contract (Oct 18, 2026): OVERRIDE — the strategy needs the
  FULL untrimmed panel.** The 120-month requirement is measured on SPY
  history going back to 1993, and BIL is never used in any signal —
  the runner's default pre-trim (to BIL's 2007-05-30 inception)
  destroys ~14 years of SPY history the classifier needs for no
  benefit: the first live signal slips from ~2003 to 2017-05-31 and the
  published track record loses its first 14 years (see §11). The
  strategy already self-trims to its first signal, so handing it the
  full panel is safe. **Code follow-up pending:** the class does not
  yet override `Algo.prepare_panel` to declare this contract; a
  runner-side change (branch + PR + Maulin's merge per §7.1) is
  required before the reference numbers reflect the strategy's own
  logic.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at each month-end close.
- **Signal → execution:** Convention A — `B_sig` holds signal-date
  weights; the runner's `B.shift(1)` applies them from the next trading
  day (earn from T+1, no lookahead).
- **Between signals:** weights held constant (forward-filled daily); no
  intra-month trading.

## 10. Worked example (illustrative)

At month-end T: 150 valid monthly sigmas in history, q20 = 0.006,
q80 = 0.012 (daily-vol units), sigma_target(T) = 0.010.

| sigma_prev(T) | State | w_raw | w (clipped) | Portfolio |
|---|---|---|---|---|
| 0.008 | medium | 1.0 | 1.00 | 100% SPY |
| 0.015 | high | 0.010/0.015 = 0.667 | 0.667 | 66.7% SPY / 33.3% BIL |
| 0.004 | low | 0.010/0.004 = 2.50 | 1.00 | 100% SPY (paper would allow 200%) |

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv`, **Oct 17, 2026 full-library run**
(runner pre-trim panel — see the §8 caveat; the track record below
starts 14 years late):

- `condvol`: **13.18% CAGR / 0.82 Sharpe / −29.30% MaxDD**
  (2017-05-31 → 2026-10-16).

These numbers reflect post-trim computation only. The strategy's own
full-panel behavior (first signal ~2003, per A3) has not been measured
in the library run — the reference will change materially once the
§8 panel-contract follow-up lands. "Needs review — no paper-figure
comparison on file" still stands.

## 12. Known deviations from the paper

1. **A1 (ETF translation):** the paper scales unfunded futures/factor
   excess returns; here the risky leg is SPY and the remainder is BIL.
2. **A2 (leverage, deliberate):** no leverage — capped at 100% SPY;
   the paper's 200% low-state cap is not implemented, so low-extreme
   months are identical to unscaled while high-extreme scale-downs are
   preserved exactly.
3. **A3:** target = expanding std of all SPY daily returns to date;
   first signal requires 120 monthly observations (the paper's 10-year
   minimum).
4. **A4 (repo timing):** the paper drops the last trading day of the
   forecast month; the repo uses the full signal month and earns from
   T+1 via the single-shift convention.
5. **A5:** monthly realized vol = sample std (ddof=1), ≥ 15 daily
   returns; states = expanding 20th/80th percentiles including the
   signal month.
6. Pre-inception BIL returns read as 1.0 (0%) — weights are zero there,
   so this is inert.

## 13. Pseudocode

```
INPUT: daily SPY closes P (FULL panel, untrimmed — §8), BIL closes (parking only)
r = P.pct_change()                                        # daily simple returns
for each month-end T:
    r_m = r within calendar month T, dropna
    sigma[T] = std(r_m, ddof=1) if len(r_m) ≥ 15 else NaN
    sigma_target[T] = expanding std of r up to and incl. T (ddof=1)
for i, T in enumerate(month-ends), i ≥ 1:
    sp, tg = sigma[T], sigma_target[T]
    if NaN(sp) or NaN(tg): continue
    hist = sigma[:T] valid; if len(hist) < 120: continue
    q20, q80 = quantile(hist, 0.20), quantile(hist, 0.80)
    state = low if sp ≤ q20 else high if sp ≥ q80 else medium
    w_raw = 1.0 if medium else tg/sp
    w = clip(w_raw, 0, 1)
    B_m[T] = {SPY: w, BIL: 1-w}
# Self-trim: start daily frame at first signal month
B_d = B_m ffilled to daily from first signal; earn from T+1 (runner shift(1))
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```

**Ambiguity flag for the builder:** `_monthly_stats` also computes
`rv`, `downside_var`, and `monthly_ret` per month — these are
diagnostics only and do not enter the signal. The mode registry key
`tickers` is read from the mode config (`self.config["tickers"]`), not
from constructor kwargs — always construct via `from_registry`.
