# Implementation Spec — Elm Market Navigator + Elm JPM

**File:** `strategy_elm.py` (class `ElmNavigator`)
**Source:** White & Haghani (2025), "Elm Market Navigator whitepaper"
(https://elmwealth.com/); Elm JPM "Value and Momentum at Asset Class
Level".
**Replication status:** labeled reconstruction. The paper's ERP signal
(risk premium = 1/PCAPE − 10yr TIPS real yield vs a 4% reference) and its
1-year-moving-average momentum gate are NOT implemented — the code
substitutes a 5yr SPY-return valuation proxy and a 12m-return-sign momentum
gate (deviations D1–D4 in the file header). Do NOT treat this file as the
paper's rule.
**Spec scope:** the `ElmNavigator` class and both registry modes.

## 1. Modes

| Mode | Idea | Assets | Rule |
|---|---|---|---|
| `elm_navigator` | Adaptive 75/25 baseline with valuation + momentum tilts | SPY, VEA, VWO, AGG (+ BIL/TIP declared, unused) | Equity weight = 0.75 × (1 + clipped tilt), clipped to [25%, 100%]; rest in bonds |
| `elm_jpm` | 50% value + 50% momentum at asset-class level | SPY, VEA, AGG (+ BIL cash, TIP declared unused) | Score = 0.5 × value + 0.5 × momentum per asset; top-2 equal-weight if the top score > 0, else 100% cash |

Per-mode parameter table:

| Mode | `tickers` (roles) | mom_adj | val thresholds | tilt clip | eq_w clip |
|---|---|---|---|---|---|
| `elm_navigator` | {us: SPY, dev: VEA, em: VWO, bond: AGG, cash: BIL, tips: TIP} | ±0.33 | val5 > 100% → −0.33; val5 < 30% → +0.33 | ±0.50 | [0.25, 1.00] |
| `elm_jpm` | {us: SPY, dev: VEA, bond: AGG, cash: BIL, tips: TIP} | n/a (score-based) | n/a | n/a | n/a (0.5/0.5 or cash) |

## 2. Universe (exact tickers and roles)

- `elm_navigator`: us `SPY`, dev `VEA`, em `VWO`, bond `AGG`, cash `BIL`,
  tips `TIP`. **In the code, the bond leg always goes to AGG** (`if _BOND
  in self.tickers` is always true) — BIL and TIP are declared but never
  receive weight (see §7).
- `elm_jpm`: us `SPY`, dev `VEA`, bond `AGG`, cash `BIL`, tips `TIP`.
  VWO is not in this mode's registry; TIP is declared but unused (cash is
  BIL).

`PRICE_TYPE = "absolute"`. Missing tickers fail loudly via the strip path.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes for the mode's tickers.
- **Lookbacks are trading-day shifts** on the (self-trimmed) daily panel:
  252 trading days ≈ 12 months, 756 ≈ 3 years, 1260 ≈ 5 years.
- **Signal calendar:** last trading day of each calendar month
  (`groupby(period).tail(1)`).
- `run()` self-trims via `strip_until_all_tickers_valid(S)`; the
  lookbacks are computed on the trimmed panel (see §8).

## 4. Signal computation (per month-end T)

### 4a. `elm_navigator`

```
mom12 = SPY_T / SPY_{T−252d} − 1
val5  = SPY_T / SPY_{T−1260d} − 1
```

- If `mom12` is NaN at T (warmup): **baseline 45% SPY / 15% VEA / 15% VWO
  / 25% AGG** (no tilt).
- Else:
  - `mom_adj = +0.33 if mom12 > 0 else −0.33` (strict `> 0`).
  - `v = val5` if valid, else `0.5` (→ no valuation tilt).
  - `val_adj = −0.33 if v > 1.0 else (+0.33 if v < 0.3 else 0)`
    (strict thresholds).
  - `total_adj = clip(mom_adj + val_adj, −0.5, +0.5)`.
  - `eq_w = clip(0.75 × (1 + total_adj), 0.25, 1.0)`; `bond_w = 1 − eq_w`.
  - Allocation: SPY = `eq_w × 0.6`, VEA = `eq_w × 0.2`, VWO = `eq_w × 0.2`,
    AGG = `bond_w`.

Resulting equity range: 0.75 × (1 − 0.5) = 37.5% … 0.75 × 1.5 = 112.5%,
clipped to [25%, 100%].

### 4b. `elm_jpm`

For each asset a ∈ {SPY, VEA, AGG} at month-end T (positional index `idx`
in the trimmed panel):

```
mom = P_a[idx]/P_a[idx−252] − 1   if idx ≥ 252 else 0
val = −(P_a[idx]/P_a[idx−756] − 1) if idx ≥ 756 else 0
score_a = 0.5 × val + 0.5 × mom
```

Rank assets by score descending. If the top score is **strictly > 0**:
top 2 assets get 0.5 each. Otherwise (top score ≤ 0): **100% BIL**.
Assets missing from the panel are excluded from scoring.

## 5. Portfolio construction (per month-end T)

- Monthly weights per §4, forward-filled to daily
  (`_monthly_to_daily`: ffill over the union of monthly and daily index).
- `X_d` = daily gross returns; `AlgoResult(X_d, B_d)`.
- The runner's `B.shift(1)` applies the one-day execution lag (signal at
  month-end-T close, effective next trading day).
- No transaction costs modeled.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| mom12 == 0 | `mom_adj = −0.33` (strict `> 0` for +) |
| val5 == 100% / 30% | No tilt at exact equality (strict `>` / `<`) |
| JPM top score == 0 | → 100% cash (strict `> 0` required) |
| JPM score ties | `sorted(..., reverse=True)` — stable, asset-list order (SPY, VEA, AGG) |
| Missing val5 | Treated as 0.5 → no valuation tilt |
| Warmup (navigator) | Baseline 45/15/15/25 (invested, not zero) |

## 7. Dead registry entries and the baseline fallback

A builder must reproduce two quirks exactly: (1) in `elm_navigator`, the
bond sleeve **always** goes to AGG — the `else: Bm[me, _CASH] = bond_w`
branch is unreachable because AGG is always in `self.tickers`, so BIL and
TIP are dead registry entries for this mode; (2) in `elm_jpm`, TIP is
likewise unused (cash = BIL) and VWO is absent from the registry. Also
note the navigator's warmup behavior: months without a valid mom12 get the
**baseline allocation** (invested), not zero weights — the track record is
fully invested from the first month-end.

## 8. Warmup, validity, and start of track record

- **Warmup:** mom12 needs 252 trading days, val5 needs 1260 (~5 years);
  JPM momentum needs 252, value 756. Computed on the **self-trimmed**
  panel (first all-valid date of the mode's tickers).
- **Track record:** 2007-07-31 → latest for both modes (VEA-inception-bound;
  the runner path).
- **Panel contract (Oct 18, 2026):** DEFAULT — trim to the common valid
  period. Reasoning: the strategy's own `run()` applies exactly this trim
  before computing, and all lookbacks (252/756/1260 trading-day shifts)
  are evaluated on the trimmed panel. The runner's pre-trim removes only
  rows the strategy would remove itself — behavior-neutral as coded. No
  `prepare_panel` override exists and none is needed — **no code
  follow-up**. (A "warmup-correct" variant that evaluated the lookbacks on
  the full panel would shift early-signal dates — e.g. the navigator could
  tilt from the trim date using SPY's pre-trim history — but that is a code
  change, out of scope; this spec documents the as-coded compute-after-trim
  ordering.)

## 9. Rebalance schedule and execution timing

- **Frequency:** monthly (both modes). The paper rebalances weekly (D3) —
  the code is monthly.
- **Signal → execution:** month-end-T close → effective next trading day
  (runner `B.shift(1)`); held until the next month-end.

## 10. Worked example

`elm_navigator`, month-end T: mom12 = +18% → mom_adj = +0.33; val5 = +120%
→ val_adj = −0.33. total_adj = 0 → eq_w = 75%: SPY 45%, VEA 15%, VWO 15%,
AGG 25%. If instead val5 = +20% (< 30%) → val_adj = +0.33, total_adj =
+0.66 → clipped to +0.5 → eq_w = 112.5% → clipped to 100%: SPY 60%, VEA
20%, VWO 20%, AGG 0%. `elm_jpm`, month-end T: scores SPY +0.06, VEA −0.02,
AGG +0.03 → top score > 0 → SPY 50% / AGG 50%. If all scores ≤ 0 → 100%
BIL.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `elm_navigator`: **8.50% CAGR / 0.53 Sharpe / −34.79% MaxDD**
  (2007-07-31 → 2026-10-16).
- `elm_jpm`: **4.48% CAGR / 0.49 Sharpe / −24.47% MaxDD**
  (2007-07-31 → 2026-10-16).

(The file header cites an older main()-convention measurement of 9.68% /
0.63 / −33.19% for 2010–2026; the figures above are the current runner-path
numbers with the one-day execution shift.)

## 12. Known deviations from the paper / write-up

1. **D1 — valuation leg:** the paper's ERP signal (1/PCAPE − 10yr TIPS
   real yield, target weight moving in the same proportion as the risk
   premium moves from 4%, max ±2/3 of baseline) is NOT implemented. No
   PCAPE, no TIPS yield, no 4% reference — substituted with the 5yr SPY
   return and arbitrary 30%/100% thresholds.
2. **D2 — momentum gate:** the paper uses price above/below the 1-year
   moving average; the code uses the sign of the 12m return.
3. **D3 — rebalance:** the paper rebalances weekly; the code is monthly.
4. **D4 — Elm JPM value leg:** the paper's EEY (excess earnings yield)
   apparatus vs TIPS; the code uses inverse 3-year return. PCAPE/TIPS are
   not proxied anywhere.
5. **Dead registry entries** (§7): TIP/BIL in navigator, TIP in JPM.

## 13. Pseudocode

```
INPUT: daily adjusted closes for the mode's tickers
S = strip_until_all_tickers_valid(panel)          # self-trim
months = last trading day of each calendar month in S
if mode == elm_navigator:
    mom12 = SPY/SPY.shift(252) − 1;  val5 = SPY/SPY.shift(1260) − 1
    for each month-end T:
        if isnan(mom12[T]): B_m[T] = {SPY:.45, VEA:.15, VWO:.15, AGG:.25}
        else:
            mom_adj = +0.33 if mom12[T] > 0 else −0.33
            v = val5[T] if valid else 0.5
            val_adj = −0.33 if v > 1.0 else (+0.33 if v < 0.3 else 0)
            total = clip(mom_adj + val_adj, −0.5, +0.5)
            eq = clip(0.75×(1+total), 0.25, 1.0)
            B_m[T] = {SPY: eq×.6, VEA: eq×.2, VWO: eq×.2, AGG: 1−eq}
else:  # elm_jpm
    for each month-end T (positional idx):
        for a in [SPY, VEA, AGG] (if in panel):
            mom = P[idx]/P[idx−252]−1 if idx ≥ 252 else 0
            val = −(P[idx]/P[idx−756]−1) if idx ≥ 756 else 0
            score[a] = 0.5×val + 0.5×mom
        ranked = sort by score desc
        if ranked and ranked[0].score > 0: B_m[T] = 0.5 each on top 2
        else: B_m[T] = {BIL: 1.0}
B_d = B_m forward-filled to daily
X_d = S.pct_change()+1;  return AlgoResult(X_d, B_d)  # runner shifts B by 1
```
