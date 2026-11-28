# Implementation Spec — Saltydog Investor tiered weekly momentum

**File:** `strategy_saltydog.py` (class `Saltydog`)
**Source:** Saltydog Investor (Richard Webb, UK) — public methodology
articles and weekly newsletters, 2024–2026 (methodology note on Zendesk,
DIY Investor interviews, MoneyWeek Tugboat updates).
**Replication status:** LABELED RECONSTRUCTION. The tier concept, the
4-week comparison rule, and the Safe-Haven fallback are public. NOT
public: the IA-sector→tier mapping, the "significantly better"
threshold, position sizing/averaging-in, and fund selection within a
tier. Every mapping choice is ours and documented below.
**Spec scope:** the `Saltydog` class and its 2 registry modes
(`SALTYDOG_MODE_REGISTRY`).

## 1. Modes

| Mode | `confirm` | Rule |
|---|---|---|
| `saltydog_4wk` | `False` | 4-week risk ladder only |
| `saltydog_4wk_12wk` | `True` | 4-week AND 12-week ladders must agree; disagreement resolves to the more defensive tier |

Per-mode parameters (shared constants in both modes):

| Parameter | Value | Meaning |
|---|---|---|
| `confirm` | `False` / `True` | whether the 12-week confirmation ladder is required |
| `W_4WK` | 20 | trading days in the 4-week lookback |
| `W_12WK` | 60 | trading days in the 12-week lookback |
| signal day | Friday (`weekday == 4`) | weekly cadence from the newsletter schedule |

## 2. Universe (exact tickers and roles)

Roles are per-algorithm, declared in the registry (`tickers` = tier-name → ETF):

| Role (tier) | Ticker | Tier meaning (our proxy mapping) |
|---|---|---|
| `safe_haven` | BIL | Safe Haven: money-market sectors |
| `slow_ahead` | IEF | Slow Ahead: GBP HY / Mixed 40-85% / Strategic Bond |
| `steady` | SPY | Steady as She Goes: UK All Companies |
| `fsa_dev` | QQQ | Full Steam Ahead Developed: N.America / Europe / smaller-cos (high-beta developed proxy) |
| `fsa_em` | EEM | Full Steam Ahead Emerging: India / EM |

Risk order (least → most risky): `RISK_ORDER = [safe_haven, slow_ahead,
steady, fsa_dev, fsa_em]`. Risky tiers for the compensation test:
`RISKY = [steady, fsa_dev, fsa_em]`. Both modes trade the identical 5
tickers; only the signal rule differs.

## 3. Data inputs and point-in-time timing

- **Prices:** daily split- and dividend-adjusted closes (Yahoo;
  `DATA_SOURCES["yahoo"] = [BIL, EEM, IEF, QQQ, SPY]`; the file's own
  `_load_prices` reads `data/taa_prices.csv` and raises `ValueError` if
  any of the 5 is missing).
- **Signal calendar:** signals are computed on **Friday closes** —
  rows of the panel index with `weekday == 4`. This is NOT a resampled
  week; it is the actual Friday trading-day row.
- **Holiday weeks:** if a calendar week has no Friday trading day, there
  is no signal row that week; the previous Friday's target is carried
  forward unchanged (daily forward-fill, §9).

## 4. Signal computation (per Friday signal date T)

Let P_i(T) be the adjusted close of tier-ETF i on Friday T.

**Step 1 — lookback returns (by tier):**

r4_k(T) = P_k(T) / P_k(T−20) − 1,   r12_k(T) = P_k(T) / P_k(T−60) − 1

computed on the tier-mapped price frame (one column per tier). Any NaN
in the 4-week vector (12-week too, in confirm mode) → no signal that
Friday.

**Step 2 — the ladder pick** (`_ladder_pick`, on a return vector r):

1. `risky_best` = tier in {steady, fsa_dev, fsa_em} with the largest
   4-week return. **Ties: Python `max` returns the first maximal
   element, i.e. order steady > fsa_dev > fsa_em.**
2. If r[risky_best] > r[slow_ahead] → hold `risky_best`.
3. Elif r[slow_ahead] > r[safe_haven] → hold `slow_ahead`.
4. Else → hold `safe_haven`.

All comparisons are **strict `>`** — "significantly better" is not
quantified publicly, so the code uses strict greater-than (documented
choice).

**Step 3 — confirmation mode** (`saltydog_4wk_12wk` only): compute
`pick4 = ladder(r4)`, `pick12 = ladder(r12)`. If they disagree, take the
more defensive tier: `min(pick4, pick12, key=RISK_ORDER.index)`.

**Step 4 — weights:** 100% in the picked tier's ETF (single position,
always fully invested; no partial tiers, no averaging-in).

## 5. Portfolio construction

`B` is a Friday-indexed frame (one row per signal Friday, 5 ticker
columns) with 1.0 in the picked tier's column. In `run_daily_direct` it
is forward-filled onto the daily calendar from the first active signal
(`B_d`), with leading rows 0.0. There is no intra-week trading.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule (code governs) |
|---|---|
| Best risky tier, tied 4-week returns | First in `RISKY` order: steady, then fsa_dev, then fsa_em |
| "Beats" test | Strict `>` at both rungs of the ladder |
| 4wk/12wk disagreement | More defensive tier wins (`RISK_ORDER` index) |
| Friday with NaN lookback returns | No signal row (previous target held) |

## 7. Costs

None modeled (no `COST_BPS` in this file).

## 8. Warmup, validity, and start of track record

- **Warmup:** no signal on any Friday before the 61st trading day of the
  internal common-valid panel — code: `if date < px.index[W_12WK]:
  continue` (i.e. the first 60 trading days cannot produce a signal).
  The r4/r12 NaN checks enforce the same bound independently.
- **Panel contract:** the strategy does **not** override
  `Algo.prepare_panel`. It relies on the runner's default panel but
  reduces it internally in `_panel()` with `dropna(how="any")` over the
  5 tickers — the warmup gate is measured on that common-valid panel.
  (The contract is therefore "default panel in; strategy trims to
  common-valid itself".)
- The track record starts at the first Friday with a valid signal;
  `run_daily_direct` raises `ValueError` if there are no valid signals
  at all.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** weekly, Friday close. The portfolio switches
  100% between tiers — full switches, not gradual averaging-in
  (documented deviation from Saltydog's averaging-in).
- **Signal → execution:** Convention A (library standard): `B[t]` is the
  target decided at Friday's close t; the runner / `AlgoResult` holds it
  from the **next trading day** via `B.shift(1)`. No lookahead.
- Between signals the target is held constant (forward-filled daily).

## 10. Worked example

Friday T, 4-week tier returns: safe_haven +0.4%, slow_ahead +1.2%,
steady +2.1%, fsa_dev +3.4%, fsa_em +0.8%.

`risky_best` = fsa_dev (3.4% is the largest risky return).
r[fsa_dev] = 3.4% > r[slow_ahead] = 1.2% → hold **QQQ at 100%**.

If instead fsa_dev were +0.9%: no risky tier beats slow_ahead (1.2%);
then slow_ahead (1.2%) > safe_haven (0.4%) → hold **IEF at 100%**.
If slow_ahead were +0.1% (< 0.4%) → hold **BIL at 100%**.

Confirm mode: if the 4-week ladder says fsa_dev but the 12-week ladder
says slow_ahead → hold IEF (more defensive).

## 11. Reference results (for validation, not for fitting)

The docstring records **no full-period headline CAGR/Sharpe per mode —
re-run before quoting any.** It records episode-level figures on the
2007-08-24 → 2026-10-09 window (observed):

- `saltydog_4wk`: 2022 bear episode — peak 2021-12-14 → trough
  2022-11-03, **−39.66%** (the window MaxDD; still underwater at
  2026-10-09). GFC episode — peak 2007-11-09 → trough 2008-11-12,
  −31.56%, recovered 2011-08-18. Full-year 2008: −8.76% vs SPY −36.24%.
- `saltydog_4wk_12wk`: 2022 episode −35.24% (2022-01-07 → 2022-12-23,
  recovered 2026-10-09). Full-year 2008: **+14.04%** with −7.77% MaxDD.

## 12. Known deviations from the source

1. US-ETF tier proxies instead of IA sectors (mapping ours, §2).
2. Strict `>` instead of an unspecified "significantly better" margin.
3. Full-tier switches instead of gradual averaging-in.
4. The `saltydog_4wk_12wk` agreement mode is our robustness variant,
   not theirs.

## 13. Pseudocode

```
INPUT: daily adjusted closes P for BIL, IEF, SPY, QQQ, EEM
px = P.dropna(how="any")                       # common-valid panel
for each Friday T in px.index with position >= 60:
    r4[k]  = P_k(T)/P_k(T-20) - 1  for each tier k
    r12[k] = P_k(T)/P_k(T-60) - 1  for each tier k
    if any NaN in r4 (or r12 when confirm): continue
    pick = ladder(r4)                          # §4 step 2
    if confirm:
        pick12 = ladder(r12)
        if pick12 != pick: pick = more-defensive(pick, pick12)
    B[T, ticker(pick)] = 1.0
B_d = B forward-filled to daily from first signal
# Convention A: runner/AlgoResult applies B.shift(1) — positions held
# from the next trading day
```

## 14. Notes / honest ambiguity flags

1. **Warmup wording:** the docstring says "no weights before 60 trading
   days"; the code skips Fridays with `date < px.index[60]`, i.e. the
   first 60 trading days cannot signal (the 61st trading day is the
   first eligible date, and the r12 NaN check binds there anyway).
2. **Risky-tier tie-break** (steady > fsa_dev > fsa_em via `max`
   first-max-wins) is code behavior not stated in the docstring — follow
   the code.
3. **Holiday weeks** with no Friday produce no signal row; the file does
   not document this explicitly — the ffill in `run_daily_direct` holds
   the prior target (code behavior governs).
