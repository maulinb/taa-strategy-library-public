# Implementation Spec — Composite Momentum (BestFolio 2024)

**File:** `strategy_compositemomentum.py` (class `CompositeMomentum`)
**Source:** BestFolio Research (2024), "Composite Momentum" strategy card
(https://bestfolio.app/strategies/composite-momentum); BestFolio TAA
Scoreboard Sep 2026 (Composite Momentum Aggressive: +2.2% Sep, +8.5%
YTD, +12.8% 1Y).
**Replication status:** LABELED RECONSTRUCTION — the card leaves the
universe partly unspecified (5 of 8 confirmed) and the "Aggressive"
variant undefined; both were inferred and validated against the Sep 2026
scoreboard (see §12).
**Spec scope:** both modes of `CompositeMomentum`.

## 1. Modes

| Mode | top_n | SPY 200d SMA gate | Defensive mix | Rule |
|---|---|---|---|---|
| `composite_standard` | 4 | Yes | 60% IEF + 40% GLD | Gate on → top-4 by 8m momentum (positive only), equal-weight; gate off or no positives → defensive |
| `composite_aggressive` | 3 | No (always invested) | 60% IEF + 40% GLD | Top-3 by 8m momentum (positive only), equal-weight; no gate |
| `composite_standard_ext` | 4 | Yes | 60% IEF + 40% GLD | Same rule as `composite_standard`, momentum pool VNQ→VGSIX |
| `composite_aggressive_ext` | 3 | No (always invested) | 60% IEF + 40% GLD | Same rule as `composite_aggressive`, momentum pool VNQ→VGSIX |

**Batch E2 `_ext` modes (Nov 25, 2026; low-drawdown audit §2):** the
two `_ext` modes are the same rules with VNQ→VGSIX in the momentum pool
(both track the MSCI US REIT index — a same-index fund splice). Seam:
VGSIX first valid 1996-05-13; windows start 2005-08-25 (same as the
originals — GLD binds + 11 month-ends). Measured overlap cost
(total-return legs, 2004-09-29→2026-11-23): VGSIX trails VNQ by
−0.10pp/yr CAGR, monthly-return corr 0.994. Runner-verified (FILE_FILTER
trial run 2, Nov 25, 2026, EXIT=0, 79 runs, 0 omitted), daily leg:
`composite_standard_ext` 2005-08-25→2026-11-23, 11.33%/0.86/MaxDD-d
−24.93% (MaxDD-m −24.00%); `composite_aggressive_ext` same window,
11.12%/0.75/MaxDD-d −26.47% (MaxDD-m −25.47%). Overlap = full window:
−0.15pp / −0.09pp CAGR vs the originals — PASS (bar 0.30pp); MaxDDs
within 0.03pp.

Shared parameters:

| Parameter | Value |
|---|---|
| `mom_months` | 8 |
| `sma_days` | 200 (daily closes) |
| Defensive mix | 0.60 `def_bond` (IEF) + 0.40 `def_gold` (GLD) |
| Positive-momentum filter | Strict `mom > 0` in both modes |

## 2. Universe (exact tickers and roles)

| Role | Tickers |
|---|---|
| Momentum pool (`funds`, 8) | `SPY, QQQ, EFA, EEM, VNQ, GLD, TLT, IEF` |
| Canary (200d SMA gate) | `SPY` |
| Defensive bond | `IEF` (60%) |
| Defensive gold | `GLD` (40%) |

**Assumption (flagged):** the card's stand-in list confirms SPY, EFA,
VNQ, TLT, IEF; QQQ, EEM and GLD are the natural complements for a
"select top 4" pool of ~8. The universe is partly assumed.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes for the 8 funds from the runner's panel.
- **Signal calendar:** month-end = last row of each calendar month.
- **Momentum:** `mom = prices_m.pct_change(8)` on month-end closes.
- **Gate (standard only):** 200-day SMA of SPY daily closes
  (`prices_daily["SPY"].rolling(200).mean()`), evaluated at each
  month-end: `risk_on = SPY_close(T) > SMA200(T)`.
- **Point-in-time:** at month-end T the momentum uses month-ends ≤ T
  and the SMA uses daily closes ≤ T.

## 4. Signal computation (per signal date T)

For the standard mode:
1. If `risk_on(T)` is NaN or False (SPY at/below its 200d SMA) →
   **defensive**: 60% IEF + 40% GLD.
2. Else: `pos` = assets with `mom_i(T) > 0` (strict), sorted descending.
   - If `pos` is empty → defensive (60% IEF + 40% GLD).
   - Else: hold the first `top_n` = 4 of `pos` at `1/len(top)` each.
     (If fewer than 4 positives exist, hold all of them at equal
     weight — the code takes `pos.index[:4]` and divides by the actual
     count.)

For the aggressive mode: step 1 is skipped (`risk_on` forced True —
always invested); steps 2+ identical with `top_n` = 3. The
drop-negative-momentum step is kept; the no-positive fallback to the
defensive mix applies (rare edge case, unvalidated).

No hard weight-sum assertion in this class (the runner checks daily
sums); by construction every branch emits weights summing to 1.0.

## 5. Portfolio construction (per signal date T)

- Risk-on: equal-weight top-N positive-momentum assets (N = 4 or 3,
  fewer if fewer positives).
- Defensive: 60% IEF + 40% GLD.
- Daily: monthly weights forward-filled onto the daily index from
  `compute_valid_start_date`; Convention A via the runner's `B.shift(1)`.
- 2026-10-13 audit fix (MINOR): removed the inner `.shift(1)` from
  `run_daily_direct` — combined with the runner's own shift it
  double-lagged every signal by one extra trading day. B_d is now
  Convention-A signal-date weights. Re-validate before quoting the
  docstring's older figures.

## 6. Tie-breaking and edge cases (normative)

| Decision | Rule |
|---|---|
| Momentum ranking ties | `sort_values(ascending=False)` — pandas default; exact ties measure-zero |
| Positive-momentum gate | Strict `mom > 0`; exactly 0.0 excluded |
| SMA gate | Strict `SPY > SMA200`; equality or NaN → defensive |
| Fewer positives than top_n | Hold all positives at `1/len(top)` (no padding with lower-ranked names) |
| No positives | Defensive mix (both modes) |
| Missing fund in panel | `ValueError` |

## 7. Gates/filters

- **Standard:** the SPY 200-day SMA gate IS the regime filter
  (defensive when SPY is below trend).
- **Aggressive:** no gate by design (validated against the scoreboard:
  top-3 WITH the gate gives YTD +2.89%, far from the scoreboard's +8.5%;
  top-3 with no gate gives +7.50% ≈ +8.5% — "Aggressive" = concentration
  + no defensive gate).
- No volatility or drawdown filters.

## 8. Warmup, validity, and start of track record

- `compute_valid_start_date`: max of (a) each fund's 9th valid monthly
  observation (`mom_months + 1`), and (b) SPY's 200th valid daily close
  (for the SMA gate). Binding: GLD (listed 2004-11) → 9th month-end ≈
  2005-08; CSV start 2005-08-25.
- `run()` calls `strip_until_all_tickers_valid(S)` before
  `run_daily_direct`.
- **Panel contract: DEFAULT (runner trims to common valid period) —
  benign.** The trim date for this 8-ticker universe is GLD's inception
  (2004-11-18); the 8-month momentum needs month-ends back to 2004-11
  and the 200d SMA needs daily SPY back to ~2005 — all exist post-trim.
  Nothing the signal needs is destroyed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at each month-end close.
- **Signal → execution:** Convention A — positions decided at T are
  held for the following month; the runner's `B.shift(1)` applies the
  one-day lag (earn from T+1, no lookahead).
- **Between signals:** weights held constant (forward-filled daily); no
  intra-month trading.

## 10. Worked example (illustrative)

Standard mode at month-end T: SPY close 512, SMA200 498 → risk-on.
8m momentums: QQQ +22%, SPY +18%, EFA +9%, VNQ +7%, GLD +4%, EEM −3%,
TLT −8%, IEF −6%. Positives sorted: QQQ, SPY, EFA, VNQ, GLD → hold top-4
(QQQ/SPY/EFA/VNQ) at 25% each. If SPY had closed at 490 (< 498) →
defensive: 60% IEF + 40% GLD.

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv`, **Oct 17, 2026 full-library run**:

- `composite_standard`: **11.81% CAGR / 0.91 Sharpe / −24.90% MaxDD**
  (2005-08-25 → 2026-10-16).
- `composite_aggressive`: **11.57% CAGR / 0.78 Sharpe / −26.45% MaxDD**
  (2005-08-25 → 2026-10-16).

Compare (file docstring, pre-Oct-13-fix vintage — re-validate before
quoting): standard 11.64%/0.7744/−26.45% (2005-09-06 → 2026-10-08);
scoreboard cross-check Sep 2026: aggressive YTD +7.50% (ours) vs +8.5%
(scoreboard) — close; Sep 2026 month: ours −0.13% vs scoreboard +2.20%.

## 12. Known deviations and assumptions

1. **Universe partly assumed:** card confirms 5 of 8 (SPY, EFA, VNQ,
   TLT, IEF); QQQ, EEM, GLD are inferred complements.
2. **Aggressive = top-3 + no gate** is inferred from scoreboard
   validation (top-3 with gate fails the YTD match; without gate
   matches).
3. **Execution:** month-end signals applied to the next month via the
   library's Convention A (no lookahead).

## 13. Pseudocode

```
INPUT: daily closes for SPY, QQQ, EFA, EEM, VNQ, GLD, TLT, IEF (runner panel)
ME = last trading day of each calendar month
mom = month-end closes .pct_change(8)
sma200 = SPY daily closes .rolling(200).mean()
for each month-end T in ME:
    if use_sma_filter and not (SPY(T) > sma200(T)):      # strict; NaN → defensive
        w = {IEF: 0.60, GLD: 0.40}; continue
    pos = assets with mom(T) > 0, sorted desc            # strict
    if pos empty: w = {IEF: 0.60, GLD: 0.40}; continue
    top = pos[:top_n]; w[a] = 1/len(top) for a in top
S = max(9th valid month-end per fund, 200th SPY daily close)  # ≈ 2005-08-25
B_d = monthly weights ffilled on daily dates ≥ S; earn from T+1 (runner shift(1))
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
