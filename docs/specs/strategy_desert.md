# Implementation Spec — Desert Portfolio (Static 30/60/10)

**File:** `strategy_desert.py` (class `DesertPortfolio`)
**Source:** PortfolioDB strategy card, "Desert Portfolio":
https://www.portfoliodb.com/portfolios/desert-portfolio — "Static 30/60/10
risk-parity-inspired". Card: 7.37% CAGR, Sharpe 0.46, max DD −17.82% over
35 years; trailing 1Y +12.0% through Aug 2026; YTD 3.66%.
**Replication status:** verified replication.
**Spec scope:** the `DesertPortfolio` class and its registry modes
(`desert`, plus the extended-window mode `desert_ext_lbma`, §1).

## 1. Modes

| Mode | Target weights | Label |
|---|---|---|
| `desert` | 60% IEF / 30% VTI / 10% GLD | Desert Portfolio (static 30/60/10) |
| `desert_ext_lbma` | 60% VFITX / 30% VFINX / 10% GLD (LBMA splice) | Desert Portfolio, extended window (static 30/60/10) |

Single base mode plus one extended-window mode (Nov 25, 2026,
low-drawdown extension program). The weights are role-keyed in the
registry (`bond: 0.60`, `equity: 0.30`, `gold: 0.10`) and resolved to
tickers at construction; the constructor raises `ValueError` if they do
not sum to 1.0 (tolerance 1e-9). The `_ext_lbma` mode keeps the same
role weights with the fund stitches of §2; the original is untouched.

## 2. Universe (exact tickers and roles)

| Role | Ticker | Target | Description |
|---|---|---|---|
| `bond` | `IEF` | 60% | iShares 7–10 Year Treasury Bond ETF (intermediate Treasuries) |
| `equity` | `VTI` | 30% | Vanguard Total Stock Market ETF (US equities) |
| `gold` | `GLD` | 10% | SPDR Gold Shares |

The heavy 60% bond weight is risk-parity inspired: intermediate-term
Treasuries carry roughly twice the volatility of stocks, so the larger
dollar allocation brings bonds closer to parity in risk contribution.
Target allocation verified against the PortfolioDB detail page (not
assumed).

**Extended-window mode `desert_ext_lbma` universe** (same roles, fund
stitches; the LBMA gold leg is a splice, VTI → VFINX is a labeled
proxy — see §12):

| Role | Ticker | Target | Description |
|---|---|---|---|
| `bond` | `VFITX` | 60% | Vanguard Intermediate-Term Treasury Fund (same index as IEF) |
| `equity` | `VFINX` | 30% | Vanguard 500 Index Fund (S&P 500 — DIFFERENT index from VTI's CRSP Total Market; labeled proxy, never a splice) |
| `gold` | `GLD` (LBMA splice) | 10% | LBMA daily-fix returns chain-linked into GLD at 2004-11-18 (see §3) |

VFITX binds: first valid 1991-10-28 → track record starts 1991-10-31
(first month-end). `prepare_panel` subsets to the mode's own legs
(VFINX/VFITX/GLD) before the default trim: the runner hands the file's
source-ticker union (IEF/VTI included), and without the subset the trim
binds on IEF's 2002-07-30 inception (trial run 2 started 2002-07-31 for
exactly this reason; the `allweather_ext_gcf` precedent).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (Yahoo `auto_adjust=True`) for
  IEF, VTI, GLD.
- **Extended mode (`desert_ext_lbma`):** daily total-return closes for
  VFINX, VFITX, and the LBMA-spliced GLD series. The gold leg is
  `taa_common.ext_splice.splice_gold_lbma_to_gld`: LBMA daily-fix
  returns (`data/gold_lbma_daily.csv`, daily LBMA fixes 1968-04-01 →
  2026-11-24, GoldPrice.com, CC BY 4.0, supplied by Maulin) before
  GLD's first valid date 2004-11-18, GLD's own prices after; bit-identical
  to GLD from the seam on (verified max|diff| 0.0); pre-seam daily and
  month-end returns match LBMA to 2.2e-16. The splice runs in
  `prepare_panel` (before the runner's trim) and in `run()` when the panel
  still carries raw GLD. FRED deleted the LBMA series Jan 2022 and the
  LBMA portal needs an IBA licence, so no FRED/portal leg exists.
- **No signals, no macro, no estimation:** the target weights are constants.
- **Rebalance dates:** actual last trading day of each calendar month,
  derived from the price index (group daily rows by calendar month, take the
  last row).
- **Valid start:** `compute_valid_start_date` = first date on which ALL
  three tickers have valid (non-NaN) data. `run()` strips the panel via
  `strip_until_all_tickers_valid` first, then `run_daily_direct` re-derives
  the same start.

## 4. Signal computation (per signal date T)

There is no signal. On every month-end T, the target weight vector is the
constant (IEF 0.60, VTI 0.30, GLD 0.10), tiled across all month-ends:
`B = tile(target, (n_month_ends, 1))`. The `_compute_monthly_weights` method
computes month-ends from the *unstripped* passed panel, but daily execution
(§9) starts at the valid start date, so pre-inception month-ends never
enter the track record.

## 5. Portfolio construction (per signal date T)

- Every month-end: IEF 0.60, VTI 0.30, GLD 0.10. Sums to 1.0 by
  construction (constructor-validated); daily rows are additionally
  asserted (`np.isclose(..., 1.0, atol=1e-10)` → hard `RuntimeError`).
- No cash leg, no buffer, no tactical deviation — the portfolio is the
  benchmark.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Weight assignment | Constant; no comparisons, no ties possible |
| Month-end date | Actual last trading day of the calendar month (not calendar month-end) |
| Missing data | `ValueError` — never silently drops a ticker (`compute_valid_start_date` raises on missing columns or empty overlap) |

## 7. Rebalance-frequency deviation (flagged)

The PortfolioDB card's Technical Notes say the portfolio "is typically
rebalanced annually"; this implementation rebalances **monthly** per the
project brief. For a static portfolio the difference is small (rebalancing
bonus accrues similarly), but it is a documented deviation from the source
spec — a builder replicating the card exactly should use annual
rebalances. The validation figures below reflect the monthly implementation.

## 8. Warmup, validity, and start of track record

- **Warmup:** none beyond data availability (`min_history_months=2`,
  unused in the daily path). The strategy needs no indicator history.
- Track record starts at the first all-three-valid date: **2004-11-30** in
  the reference data (GLD launched 2004-11-18; the runner reports the first
  month-end, 2004-11-30).
- **Panel contract (Oct 18, 2026):** DEFAULT — trim to the common valid
  period. The runner's `dropna(how="any")` pre-trim is fully benign: a
  static portfolio has no rolling indicator, so no warmup history exists to
  destroy. The trim date (first all-valid) is exactly the strategy's own
  valid start.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, on the last trading day of each calendar
  month. The portfolio is rebalanced to target every month regardless of
  drift.
- **Signal → execution:** Convention A — `run_daily_direct` returns B_d[t] =
  target weights decided at close t; the runner's `B.shift(1)` applies the
  one-day execution lag (T+1). (The pre-2026-10-13 inner `.shift(1)`
  double-lagged to t+2 — removed.)
- **Between signals:** target weights forward-filled onto each trading day;
  positions drift with market moves intra-month (no intra-month trading).
- **Daily returns accounting:** r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1).

## 10. Worked example

On any month-end T (e.g., 2024-01-31), the target is IEF 0.60 / VTI 0.30 /
GLD 0.10. If at the prior close the drifted weights were IEF 0.58 / VTI
0.33 / GLD 0.09, the rebalance sells ~2pp of VTI and buys IEF/GLD back to
target. The rebalance takes effect on the next trading day (2024-02-01)
and the weights then drift until the February month-end.

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv` — Oct 17, 2026 full-library run
(runner path, T+1 execution, window 2004-11-30 → 2026-10-16):

- `desert`: **6.75% CAGR / 1.04 Sharpe / −18.81% MaxDD**

Docstring validation (standalone, same code): 6.71% / 1.01 / −18.8%
(2004-11-18 → 2026-10-08) vs PortfolioDB card 7.37% / 0.46 / −17.8% (35y);
10Y 6.17% vs card 6.02%; 2025 calendar +16.1% vs +16%; YTD(Aug) +3.7% vs
+3.7% — all exact. Sharpe is not directly comparable (ours is CAGR/vol
with no risk-free subtraction; the card subtracts ~4.5% avg T-bill).

**Extended-window mode** (runner FILE_FILTER trial run 3, Nov 25, 2026;
197 ran, 0 omitted; total-return leg, daily basis):

- `desert_ext_lbma`: **7.05% CAGR / 1.165 Sharpe / −15.40% MaxDD-daily /
  −14.66% MaxDD-monthly** (1991-10-31 → 2026-11-23). Overlap (original's
  window 2004-11-30 → 2026-11-23): 6.46% vs original 6.63% (**−0.17pp**
  CAGR, inside the pre-registered 0.3pp bar — better than the −0.27pp
  expectation); overlap MaxDD −15.40% vs −18.81% (same Oct 2022 episode;
  trough Oct 14 vs Oct 20 — monthly grid). Original bit-identical to
  attempt-39 in the same run.

## 12. Known deviations from the paper / write-up

1. **Rebalance frequency:** monthly here vs "typically annually" on the
   card (flagged, §7).
2. **Sharpe definition:** ours excludes the risk-free rate; the card's
   0.46 subtracts ~4.5% average T-bill — not comparable.
3. **Execution timing:** T+1 (library convention); the card assumes its
   own rebalance-day convention.
4. **Extended mode (`desert_ext_lbma`, KNOWN DISCREPANCY):** VTI →
   VFINX is a DIFFERENT-index labeled proxy (CRSP Total Market vs S&P
   500; −0.31pp/yr, TE 2.4%/yr) — never called a splice. IEF → VFITX is
   a same-index splice (both Bloomberg US Treasury 5–10 Year; ER gap
   −0.30pp/yr). The pre-seam gold leg is gross spot: +0.41pp/yr vs GLD
   on the overlap = exactly GLD's 0.40% expense ratio. Monthly-return
   corr LBMA vs GLD 0.979; daily corr 0.67 — LBMA-fix timing vs the US
   close, which washes out at monthly frequency (this mode rebalances
   monthly). The plan assumed FRED's monthly-average LBMA series; the
   supplied file is daily fixes, so month-end levels are sampled
   directly from the daily fixes and the returns-space splice is
   unchanged.

## 13. Pseudocode

```
INPUT: daily adjusted closes P for IEF, VTI, GLD
TARGET = {IEF: 0.60, VTI: 0.30, GLD: 0.10};  assert sum == 1.0
M = actual last trading day of each calendar month in P
for each signal date T in M:  emit TARGET            # no signal; constant
S = first date with all three tickers non-NaN        # 2004-11-30 in reference data
# Daily expansion (Convention A):
B_d = TARGET forward-filled onto each trading day ≥ S
each month's target takes effect from the next trading day (runner B.shift(1))
portfolio daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```
