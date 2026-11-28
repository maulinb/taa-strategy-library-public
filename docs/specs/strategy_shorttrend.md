# Implementation Spec — Short-Term Trend (Molyboga, Swedroe & Qian 2020)

**File:** `strategy_shorttrend.py` (class `ShortTermTrend`)
**Source:** Molyboga, Swedroe & Qian (2020), "Short-Term Trend: A Jewel Hidden
in Daily Returns", Journal of Portfolio Management 46(3), 80–93.
**Replication status:** LABELED RECONSTRUCTION — the paper is paywalled; the
implementation is built from the published concept plus the build brief's rule
specification. No open summary with exact published figures was found, so
there is no published number to validate against.
**Spec scope:** both modes of `SHORT_TREND_MODE_REGISTRY`.

## 1. Modes

| Mode | Rebalance | Difference |
|---|---|---|
| `shorttrend_weekly` | weekly | canonical: rebalance on the last trading day of each ISO week |
| `shorttrend_monthly` | monthly | comparison variant: identical signals and vol sizing, rebalanced at month-ends |

## 2. Universe (exact tickers and roles)

| Role | Ticker | Sleeve |
|---|---|---|
| `equity` | SPY | equity proxy |
| `bond` | TLT | bond proxy |
| `gold` | GLD | gold proxy |
| `commodity` | DBC | commodity proxy |

Four liquid ETF proxies for the paper's ~78 futures contracts across
equities/bonds/commodities/FX (our deviation — no futures data, no FX sleeve).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (auto-adjusted) for the four sleeves —
  the runner's price panel in the library path; `main()` downloads via
  `yfinance` from 2000-01-01 for standalone validation.
- **Common history only:** the panel is trimmed to dates where ALL sleeves
  have data (`dropna(how="any")`) — no zero-filling through a sleeve's
  pre-inception period (e.g. DBC inception).
- All inputs use data available at each date's close (no lookahead).

## 4. Signal computation (per date t)

For each sleeve, on daily closes through t:

**Step 1 — Direction: majority vote of three lookback signs.**

For each lookback `lb ∈ (21, 63, 252)` trading days (≈1m/3m/12m):
`sign_t(lb) = sign(P_t / P_{t−lb} − 1)`.
`direction_t = sign(sign_t(21) + sign_t(63) + sign_t(252))` — the sign of the
sum of the three votes (a 2-vs-1 split takes the majority side). With three
±1 votes the sum is always odd, so direction ∈ {−1, +1} (ties impossible).

**Step 2 — Vol-based position sizing.**

- 63-day realized vol, annualized: `vol_t = stdev(r_{t−62..t}) × √252`,
  clipped below at 0.01 to avoid division by zero in dead series.
- Per-sleeve raw weight: `w_t = direction_t × (0.10 / vol_t)`, clipped to
  `±3.0` (`MAX_LEV = 3.0`).
- Portfolio scaling: `w_t /= √N` with N = 4 sleeves (diagonal approximation
  to target ~10% ex-ante portfolio vol).

**Step 3 — Long/short per sleeve, uncapped gross exposure.** Gross exposure
floats with vol targeting (managed-futures practice); it is NOT capped at
100%. (Both the 10% vol target and the 1/√N scaling are OUR specification;
the paper targets constant portfolio vol with the exact target undisclosed.)

## 5. Rebalance schedule and execution timing

- **Weekly mode:** rebalance dates = last trading day of each ISO week
  (grouped by ISO year + ISO week — ISO-year correctness matters at
  year-end, e.g. Dec 31 in ISO week 1 must not merge with December's group).
- **Monthly mode:** rebalance dates = last trading day of each calendar month.
- The signal stored at a rebalance date uses data through that date's close;
  the runner's `B.shift(1)` applies it from the next trading day
  (Convention A: 1-day signal→execution gap).
- Between rebalance dates, weights are forward-filled (constant), NaN where
  warmup is incomplete.

## 6. Warmup

`WARMUP_DAYS = 320` (> 252 + 63, i.e. the longest lookback plus the vol
window plus margin). No weights before the 320th day of the common-history
panel. `min_history_days = 320` on the Algo base.

## 7. Panel contract

**Runner default panel (no `prepare_panel` override).** The strategy reads
the four sleeves from the runner's shared price panel (`run_daily_direct`),
which it self-trims to common history internally. It does not self-load
(except in standalone `main()` validation).

## 8. Reference results (for validation, not for fitting)

Re-run 2026-10-13, Convention A, yfinance daily, common history from DBC
inception (docstring SOURCE block):

- `shorttrend_weekly`: **5.45% CAGR / 0.46 Sharpe / −27.66% MaxDD**
  (2007-05-18 → 2026-10-13; realized vol 11.7% vs 10% target).
- `shorttrend_monthly`: **4.90% CAGR / 0.40 Sharpe / −23.53% MaxDD**
  (2007-05-31 → 2026-10-13; realized vol 12.2%).

No published figures exist to validate against — labeled reconstruction;
these are OUR backtest only.

Crisis-alpha check (observed): 2008 +12.8%, 2020 +8.7%, 2022 +1.0% — the
short-horizon sleeve earned its keep in every recent crisis.

## 9. Known deviations / ambiguity flags

1. **Universe:** 4 liquid ETF proxies vs the paper's ~78 futures contracts;
   no futures data, no FX sleeve. Results are not paper-comparable.
2. **Signal aggregation:** equal-weighted sign voting across the three
   lookbacks — the paper's exact multi-lookback weighting is undisclosed.
3. **Vol target 10% and 1/√N portfolio scaling:** our specification.
4. **Per-asset leverage clipped at 3x; gross exposure uncapped.**

## 10. Pseudocode

```
INPUT: daily closes for SPY, TLT, GLD, DBC, common-history only
for each trading day t (t >= 320th day):
    for each sleeve:
        votes = sign(P_t/P_{t-21}-1) + sign(P_t/P_{t-63}-1) + sign(P_t/P_{t-252}-1)
        direction = sign(votes)                      # majority vote, ±1
        vol = stdev(daily rets over last 63d) * sqrt(252), clipped ≥ 0.01
        w = direction * (0.10 / vol); clip to [-3, 3]
    w = w / sqrt(4)
    if t is a rebalance date (last trading day of week | month):
        B[t] = w                                     # NaN otherwise → ffilled
B = monthly/weekly weights ffilled onto the daily index
# Runner B.shift(1): 1-day execution gap.
```
