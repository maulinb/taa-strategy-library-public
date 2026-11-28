# Implementation Spec — Downside Risk Parity (Luo-style)

**File:** `strategy_downsideriskparity.py` (class `DownsideRiskParity`)
**Source:** Luo et al., "Downside Risk Parity", *Journal of Portfolio
Management* (2022).
**Replication status:** LABELED RECONSTRUCTION — the paper is paywalled;
concept-level replication only. No published figures were replicated; all
numbers are this implementation's, not the paper's.
**Spec scope:** the `DownsideRiskParity` implementation and its single
registry mode `downside_rp`.

## 1. Modes

| Mode | Universe | Lookback | Rebalance | Weighting |
|---|---|---|---|---|
| `downside_rp` | SPY / TLT / GLD / DBC | 252 trading days | Monthly | Inverse downside semideviation, renormalized |
| `downside_rp_ext` | SPY / TLT / GLD / PCRIX | 252 trading days | Monthly | Inverse downside semideviation, renormalized |

**Batch E2 `_ext` mode (Nov 25, 2026; low-drawdown audit §2):**
`downside_rp_ext` is the `downside_rp` rule with DBC→PCRIX (different
commodity index + TIPS collateral — a labeled PROXY, not a same-index
splice). Seam: PCRIX first valid 2002-07-01; window starts 2005-11-30
(GLD 2004-11-18 + 252d lookback). Measured overlap cost (total-return
legs, 2006-02-06→2026-11-23): PCRIX trails DBC by −0.53pp/yr CAGR,
monthly-return corr 0.907. Runner-verified (FILE_FILTER trial run 2,
Nov 25, 2026, EXIT=0, 79 runs, 0 omitted): 2005-11-30→2026-11-23,
7.47%/0.81/MaxDD-d −23.48% (MaxDD-m −21.26%), daily leg. Overlap vs
`downside_rp` (2007-01-31→2026-11-23) −0.11pp CAGR — PASS (bar 0.30pp).
MaxDD caveat (disclose per mode, T1 precedent): the `_ext` MaxDD is
2.53pp deeper daily / 3.16pp deeper monthly — same GFC episode, ext
trough 2008-10-27 vs orig 2008-11-12 (PCRIX fell harder/longer than
DBC in 2008).

One mode only. The concrete construction rule (our specification of the
paper's concept): weights inversely proportional to downside
semideviation computed on negative daily returns only, rebalanced
monthly, long-only, fully invested, no leverage, no vol target.

## 2. Universe (exact tickers and roles)

**Universe (4 ETFs):** `SPY` (US equity), `TLT` (long Treasuries), `GLD`
(gold), `DBC` (commodities). `DATA_SOURCES["yahoo"] = ["DBC", "GLD",
"SPY", "TLT"]`. The paper's exact universe is behind the paywall; this
multi-asset ETF set is our documented choice (deviation D1).

**Cash leg:** none — fully invested, weights sum to 1.0 at all times.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes of the 4 ETFs from the runner's panel.
  `run(S)` first applies `strip_until_all_tickers_valid(S)` — rows are
  dropped until ALL tickers have valid (non-NaN) data — then
  `run_daily_direct` works on the stripped panel.
- **Signal calendar:** monthly. Month-ends are the last row of each
  calendar month in the stripped panel (`groupby(index.to_period("M")).
  tail(1)` — the last observed trading-day row of the month).
- **Returns:** daily simple returns `pct_change()` on the stripped panel.

## 4. Signal computation (per month-end T)

Let `r_d` be the daily returns in the trailing window `[T−252d, T]`
(`rets_d.loc[:T].tail(252)`).

**Step 1 — warmup gate:** if fewer than 252 daily returns are available
(`len(hist) < 252`), no signal is emitted for T (the row stays 0).

**Step 2 — downside semideviation (zero threshold, Markowitz-style):**

sd_i(T) = sqrt( mean( r_d² ) over days d in the window with r_d < 0 )

computed with `neg = hist.where(hist < 0, 0.0)` then
`sqrt((neg**2).mean())` — the mean is over ALL 252 days (non-negative
days contribute 0), so this is the standard downside semideviation about
a zero threshold. A zero sd is replaced by NaN (division guard).

**Step 3 — inverse weights:**

w_i(T) = (1 / sd_i(T)) / Σ_j (1 / sd_j(T))

Tickers with NaN sd get 0 (reindexed with `fillna(0.0)`); note this
reintroduces a subtle non-renormalization if some ticker is NaN — in
practice guarded by the warmup gate and the all-NaN skip (if every sd is
NaN the month is skipped).

## 5. Portfolio construction (per month-end T)

- **Weights:** as computed in §4; long-only, no leverage, sum to 1.0.
- **Guard:** after forward-filling monthly weights onto the daily index,
  every live day's weights are asserted to sum to 1.0 (tolerance 1e-6);
  violation raises `RuntimeError` (fail loudly, never silently
  renormalize).
- **Convention A:** `B_d[t]` carries the weights decided at close t; the
  runner's `B.shift(1)` applies the one-day execution lag. The monthly
  weights are forward-filled onto the daily index (union of monthly and
  daily indexes, then `reindex(px.index)`), held constant between
  month-ends.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Downside threshold | Strict `r_d < 0`; exactly-0.0 return days are NOT downside days |
| Zero semideviation | `sd = 0` → NaN → excluded from the inverse weighting (weight 0) |
| Fewer than 252 obs | No signal that month (row stays 0) |
| All sds NaN | Month skipped (row stays 0) |
| Daily weight sums | Hard assertion Σw = 1.0 ± 1e-6 on live days |

## 7. Valid start date

`compute_valid_start_date` requires `LOOKBACK_DAYS + 5 = 257` daily
observations per asset and returns the maximum over assets of the 257th
observation's date. The track record is restricted to `px.loc[start_date:]`.
Missing tickers or < 257 observations raise `ValueError` (fail loudly).

## 8. Warmup, validity, and start of track record

- **Warmup is panel-relative (current code):** the 252-day downside
  semideviation is computed on the panel AFTER `strip_until_all_tickers_
  valid` removes all pre-trim rows. The first month-end with 252 trailing
  daily returns therefore lands ~12 months after the first-all-valid
  date (DBC starts 2006-02-03 → first signals ≈ 2007-01-31).
- **Panel contract (Oct 18, 2026):** NON-DEFAULT — the strategy needs the
  **full untrimmed panel** so the 252-day downside semideviation warms up
  on real history (SPY/TLT/GLD all have ample pre-trim history; only DBC
  drives the trim). Per pretrim_analysis.md bucket (b): a 252-trading-day
  rolling lookback is present AND ≥1 month of pre-trim history exists —
  the default trim destroys up to ~12 months of warmup, delaying the
  first valid signal by up to the full lookback and changing every signal
  that reaches into the trimmed region.
  **Code follow-up pending:** no `prepare_panel` override exists, and
  `run()` itself calls `strip_until_all_tickers_valid(S)` (re-trimming
  even a full panel) — the monthly-weight computation must move to the
  untrimmed panel with the track record trimmed afterward at
  `compute_valid_start_date`. Do NOT change results until this lands.
- `min_history_months = 13` (base-class metadata).

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. The full portfolio is rebalanced at
  each month-end signal whether or not weights changed.
- **Signal → execution:** the month-end-T signal is decision-aligned
  (recorded at T) and effective from the next trading day (T+1) via the
  runner's shift. No lookahead: the semideviation window ends at T.
- **Between signals:** target weights held constant (forward-filled) on
  each daily trading day until the next month-end.
- **Costs:** none modeled.

## 10. Worked example

At month-end T the trailing-252d downside semideviations (annualized
equivalents shown for intuition) are: SPY 14.2%, TLT 8.9%, GLD 10.4%,
DBC 18.6%.

Inverse scores: 1/0.142 = 7.04, 1/0.089 = 11.24, 1/0.104 = 9.62,
1/0.186 = 5.38; sum = 33.27.

Weights: SPY 21.2%, TLT 33.8%, GLD 28.9%, DBC 16.2% — the low-downside-vol
assets (bonds, gold) dominate, exactly the intended "equal pain, not
equal wiggle" allocation. Effective from the next trading day, held all
month.

## 11. Reference results (for validation, not for fitting)

From the Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `downside_rp`: **7.67% CAGR / 0.83 Sharpe / −20.94% MaxDD**
  (2007-01-31 → 2026-10-16).

The file's own docstring reports 7.50%/0.91/−20.97% (2007-02-28 →
2026-10-13, standalone `main()` path) — close, the small differences are
path/window artifacts, not a defect. Drawdown episodes (from the
implementation's backtest, all observed): Jul–Nov 2008 −21.0% (GFC: all
sleeves printed down-days together — the parity breaks exactly when
downside vols spike in unison); Mar 2022–Oct 2022 −19.0% (joint
stock/bond selloff; the rule procyclically cut bonds into weakness);
Jun 2014–Jan 2016 −17.5% (oil grind lower bled DBC).

## 12. Known deviations from the paper

1. **Universe (D1):** SPY/TLT/GLD/DBC is our choice; the paper's exact
   universe is behind the paywall.
2. **No leverage/vol target (D2):** kept unlevered at 100% invested
   rather than inventing a vol target.
3. **Semideviation threshold (D3):** zero threshold on daily total
   returns (Markowitz downside semivariance); the paper may use a
   different threshold/frequency — not verifiable from the concept.

## 13. Pseudocode

```
INPUT: daily close panel P (SPY, TLT, GLD, DBC)
S = strip_until_all_tickers_valid(P)      # current code; see §8 follow-up
rets = S.pct_change()
month_ends = last trading-day row of each calendar month in S
B = zeros(month_ends × 4)
for each month-end T:
    hist = rets.loc[:T].tail(252)
    if len(hist) < 252: continue           # warmup: no position
    neg = hist.where(hist < 0, 0.0)
    sd = sqrt((neg**2).mean())              # downside semidev, zero threshold
    sd = sd.replace(0, NaN)
    if sd all NaN: continue
    w = (1/sd) / (1/sd).sum()
    B.loc[T] = w
start = max over assets of 257th daily observation   # compute_valid_start_date
B_d = B ffill-reindexed onto S.index from start      # Convention A
assert live daily rows sum to 1.0 (tol 1e-6)
each month-end's weights take effect the next trading day, held all month
```
