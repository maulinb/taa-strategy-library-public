# Implementation Spec — EFA-SPY Spread Momentum

**File:** `strategy_efaspyspread.py` (class `EFASpySpread`)
**Source:** Quantpedia, early 2026 — spread-momentum research family:
(1) "Why Do US Stocks Outperform EM and EAFE Regions?" (trend-following
rules on SPY-vs-theme spreads, 6M–3Y lags); (2) "Systematic Allocation in
International Equity Regimes" (time-series momentum on the EFA-SPY spread;
12–24M lookbacks optimal; 6M whipsaws, 36M lags). Saved snapshot:
`docs/literature/web/efaspyspread-quantpedia/paper-page.pdf` (2026-10-17).
**Replication status:** LABELED RECONSTRUCTION. The exact Quantpedia
article text for the ROC/SMA spread-momentum piece was not retrievable at
build time (fetches timed out 2026-10-13); this file implements the build
spec: momentum on the dollar-neutral EFA-SPY spread, ROC and SMA variants.
**Spec scope:** the `EFASpySpread` class and both registry modes.

## 1. Modes

| Mode | Variant | Lookback | Rule |
|---|---|---|---|
| `efaspy_roc` | `roc` | 12 months | Signal = sign of the 12-month rate of change of the spread value |
| `efaspy_sma` | `sma` | 12 months | Signal = sign of (spread level − trailing 12-month SMA of spread) |

Per-mode parameter table:

| Mode | `tickers` (roles) | `variant` | `lookback_months` | `min_history_months` |
|---|---|---|---|---|
| `efaspy_roc` | {efa: EFA, spy: SPY} | roc | 12 | 13 |
| `efaspy_sma` | {efa: EFA, spy: SPY} | sma | 12 | 13 |

## 2. Universe (exact tickers and roles)

- **efa:** `EFA` (iShares MSCI EAFE).
- **spy:** `SPY` (SPDR S&P 500).

Two tickers, no cash leg, no absolute-momentum filter. `PRICE_TYPE =
"absolute"`. `run()` fails loudly if either ticker is missing
(`strip_until_all_tickers_valid`).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes for EFA and SPY.
- **Month-end series:** last trading day of each calendar month
  (`groupby(period).tail(1)`), forward-filled across months with missing
  data.
- **Spread value:** `S_t = EFA_t / SPY_t` at month-end — defined as the
  value of a month-end-rebalanced dollar-neutral long-EFA/short-SPY book.
- `run()` self-trims via `strip_until_all_tickers_valid(S)` before
  computing (see §8).

## 4. Signal computation (per month-end T)

Let `W = 12`.

**ROC variant (`efaspy_roc`):**

```
mom(T) = S_T / S_{T−12} − 1        # 12-month rate of change of the spread
signal = +1 if mom(T) > 0 else −1  # strict; mom == 0 → −1
```

Needs W+1 = 13 spread observations: the first W month-ends are skipped
(`i < W`), plus any month-end with NaN mom.

**SMA variant (`efaspy_sma`):**

```
sma(T) = mean(S_{T−11} .. S_T)     # trailing 12-month SMA, min_periods=12
signal = +1 if S_T > sma(T) else −1  # strict; S_T == sma → −1
```

Needs W = 12 observations: month-ends with `i < W−1` or NaN sma are
skipped.

**Positions from the signal (both variants):**

- signal +1 → `{EFA: +1.0, SPY: −1.0}` (long the spread)
- signal −1 → `{EFA: −1.0, SPY: +1.0}` (short the spread)

## 5. Portfolio construction (per month-end T)

- The book is **never flat and has no cash leg**: always 200% gross
  (100% long / 100% short), matching the spec's "long spread … and vice
  versa".
- Monthly weights forward-filled to daily from the first valid signal;
  `X_d` = daily gross returns of EFA/SPY; `AlgoResult(X_d, B_d)`.
- The runner's `B.shift(1)` applies the one-day execution lag (Convention
  A): the signal decided at month-end T is effective the next trading day.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| ROC exactly 0 | → −1 (strict `> 0` for +1) |
| Spread == its SMA | → −1 (strict `>` for +1) |
| Warmup month-ends | Skipped (zero weights, not carried) |
| Sign convention | EFA-minus-SPY: positive spread momentum = long EFA / short SPY |

## 7. Dollar-neutral book and the no-flat rule

"Dollar-neutral" here means equal 100%/−100% dollar legs, **not** currency
hedging. There is deliberately no neutral/flat state and no
absolute-momentum gate — the strategy is always 200% gross invested, which
is why the drawdowns are so large relative to the returns (§11). A builder
must not "improve" this by adding a flat regime: the always-invested
property is the spec.

## 8. Warmup, validity, and start of track record

- **Warmup:** 13 month-end spread observations (ROC) / 12 (SMA), counted on
  the trimmed panel. EFA inception 2001-08-27 is the binding ticker, so the
  trimmed panel's first month-end is 2001-08-31.
- **Track record:** first valid signal — ROC: 2002-08-30 (13th month-end);
  SMA: 2002-07-31 (12th month-end). Leading zero rows are trimmed.
- **Panel contract (Oct 18, 2026):** DEFAULT — trim to the common valid
  period. Reasoning: the code's own `run()` applies the same trim first,
  and — critically — **EFA has no pre-trim history to destroy**: the spread
  cannot be computed before EFA exists, so the full panel and the trimmed
  panel produce bit-identical signals. The warmup is inception-bound, not
  trim-bound. Pre-trim-analysis bucket (a), benign. No `prepare_panel`
  override exists and none is needed — **no code follow-up**.

## 9. Rebalance schedule and execution timing

- **Frequency:** monthly. Signal at month-end-T close; effective next
  trading day via the runner's `B.shift(1)`; held all month.
- No transaction costs modeled.

## 10. Worked example

Month-end T: EFA = 70.00, SPY = 450.00 → S_T = 0.1556. Twelve month-ends
earlier S_{T−12} = 0.1500 → mom = +3.7% > 0 → signal +1 → {EFA: +1, SPY: −1}
for the next month. SMA variant: trailing-12m mean of S = 0.1580; S_T =
0.1556 < 0.1580 → signal −1 → {EFA: −1, SPY: +1}. The two variants can
disagree — the SMA is slower to flip after long trends because the mean
must catch up to the level.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `efaspy_roc`: **1.69% CAGR / 0.17 Sharpe / −36.05% MaxDD**
  (2002-08-30 → 2026-10-16).
- `efaspy_sma`: **1.80% CAGR / 0.18 Sharpe / −28.03% MaxDD**
  (2002-07-31 → 2026-10-16).

Weak absolute returns with very large drawdowns — consistent with the
source pieces' explicit warning that spread-trend variants carry very high
drawdowns, and with the post-1990 regime being persistently
long-SPY/short-EFA (the EFA-SPY spread drifts down for most of the sample,
so the +1/long-spread side fights the secular trend).

## 12. Known deviations from the paper / write-up

1. **Sign convention:** the related Quantpedia pieces frame the spread as
   long-SPY/short-EFA; this spec frames it as EFA-minus-SPY and goes long
   when EFA momentum leads. Same trade with flipped sign — do not "fix"
   the sign to match that piece.
2. **Sample is EFA-inception-bound** (2001-08-27 →) vs the posts'
   multi-decade windows; pre-2001 multi-year EAFE trends are not in the
   sample.
3. **Single 12M lookback per variant** rather than the posts' lookback
   batteries.
4. **Signal series choice** (EFA/SPY price ratio) and the monthly-rebalance
   convention are spec decisions, not paper quotes.

## 13. Pseudocode

```
INPUT: daily adjusted closes for EFA, SPY
S = strip_until_all_tickers_valid(panel)     # self-trim; EFA inception binds
prices_m = last-trading-day-of-month closes, ffill'd
spread S_t = EFA_t / SPY_t
for each month-end T (index i):
    if variant == roc:
        if i < 12 or isnan(S_T / S_{T−12} − 1): continue
        sig = +1 if (S_T / S_{T−12} − 1) > 0 else −1
    else:  # sma
        sma = mean(S_{T−11..T})  (needs 12 obs); if i < 11 or isnan: continue
        sig = +1 if S_T > sma else −1
    B_m[T] = {EFA: +sig, SPY: −sig}           # always ±1 / ∓1; never flat
B_d = B_m forward-filled to daily from the first valid signal
X_d = pct_change()+1;  return AlgoResult(X_d, B_d)  # runner shifts B by 1
```
