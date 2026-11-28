# Implementation Spec — Defensive Asset Allocation (Keller & Keuning 2018), mutual-fund universe

**File:** `strategy_daa3.py` (class `DefensiveAssetAllocation`)
**Source:** Wouter J. Keller & Jan Willem Keuning (2018), "Breadth Momentum
and the Canary Universe: Defensive Asset Allocation" (SSRN abstract=3212862).
**Replication status:** verified replication.
**Spec scope:** the two registry modes `daa` and `daa_sahm` (the latter is
a Sahm-gated twin added 2026-10-15 per ticket #78). The same file also
contains CSV-export helpers and a standalone `main()` that resolves a gold
proxy — the library path (below) does NOT do gold-proxy resolution.

## 1. Modes

| Mode | top_n | lookback_months | sahm_gate | Cash |
|---|---|---|---|---|
| `daa` | 6 | 12 | No | VFISX |
| `daa_sahm` | 6 | 12 | Yes | VFISX |

The sahm twin is generated programmatically from the base config
(`sahm_gate=True`, label + " (Sahm-gated)"). All logic is otherwise
identical.

## 2. Universe (exact tickers and roles)

From the centralized `universe8` DAA dict (code reads roles from
`universe8`, never literals):

**Risky assets (10):** `VFINX` (S&P 500), `NAESX` (small cap), `FDIVX`
(international), `VEIEX` (emerging), `VGSIX` (REITs), `VUSTX` (long
Treasury), `VWEHX` (high yield), `VBMFX` (total bond), `PCRIX`
(commodities), `VFITX` (intermediate Treasury).
**Canary assets (2):** `VEIEX`, `VBMFX` (subset of risky).
**Cash asset:** `VFISX` (short-term Treasury — the single cash leg).
**Defensive assets:** defaults to `[cash]` = `[VFISX]` (not used in the
Easy-Trading defensive branch — §4).

Effective traded universe = the 11 unique tickers above. If any is missing
from the input panel, the implementation raises `ValueError` (fail loudly).
Note: gold proxies (`SCGDX`/`SGGDX`) exist in `universe8` but are only
resolved in standalone `main()`; the library path trades the 11 tickers
above with PCRIX as the commodity leg.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes (mutual-fund NAVs; total-return). The runner
  supplies the panel; `run()` strips it to the first all-valid date.
- **Monthly grid:** `month_end(prices, "last")` — calendar month-end
  labels — then `.ffill()` for month-end gaps.
- **Momentum (Keller's DAA score):** for each ticker,

  MOM(T) = 12·r1 + 4·r3 + 2·r6 + 1·r12

  where r_k = simple k-month return (`pct_change(k)` on month-end prices).
  This is a weighted sum of returns, NOT a return itself. Requires 12
  valid trailing month-ends.
- **Signal → execution:** the monthly signal is mapped onto the **last
  trading day of each calendar month** (derived from the price index, not
  the calendar label — fixed 2026-10-12; previously ~30% of rebalances
  were silently skipped on weekend month-ends). The daily engine is a
  **fixed-shares** simulation (see §9), not a B.shift(1) accounting.

## 4. Signal computation (per month-end T, T at index ≥ 12)

Let canary_mom be MOM(T) for the 2 canary assets (VEIEX, VBMFX).

**Step 1 — canary count:**

b(T) = #{ canary assets with MOM(T) ≤ 0 }   # note: ≤ — exactly 0 counts as bad
B = 2 (total canaries)
CF(T) = b(T) / B ∈ {0, 0.5, 1.0}            # cash fraction

**Step 2 — defensive gate:**

is_defensive = (b(T) > 0)   # ANY bad canary → defensive
Sahm-gated modes: is_defensive = (b(T) > 0) AND SahmTrigger(T)
  where SahmTrigger comes from `data/sahm_gate.sahm_trigger_at`
  (Sahm Rule ≥ 0.5 on monthly UNRATE with a one-month release lag —
  for a signal in calendar month M, the Sahm state through M−1;
  missing → False = gate open).

**Step 3 — full offense (not defensive, so CF = 0):**

selected = top `top_n` = 6 risky assets by MOM(T), descending
w = 1/6 each on the selected; 0 elsewhere; nothing to cash.

**Step 4 — defensive mode, "Easy Trading" (paper §2; fixed 2026-10-15):**

n_risky = int(top_n × (1 − CF))   # CF=0.5 → 3; CF=1.0 → 0
If n_risky > 0: selected = top n_risky risky assets by MOM(T) (NaNs
dropped, capped at available names); each gets (1 − CF)/n_risky.
Then: w[cash] += CF.

So with one bad canary (CF = 50%): top-3 risky share 50% equally,
VFISX gets 50%. With two bad canaries (CF = 100%): 100% VFISX.
**The defensive bond universe is NOT used** — the (1−CF) sleeve always
goes to scaled top-T risky per the paper, and cash is the single VFISX
leg (not the paper's best-of-SHY/IEF/LQD).

**Step 5 — row assembly:** `B.loc[T, selected] = (1−CF)/len(selected)`;
`B.loc[T, cash] += CF`. Rows before index 12 are all zero. Weights on a
signal month always sum to 1.0 when a signal exists (CF + (1−CF) = 1).

## 5. Portfolio construction

- Monthly target weights from §4 (always sum to 1 across the 11 tickers).
- The daily engine (§9) converts targets into a buy-and-hold fixed-shares
  portfolio: **weights drift between rebalances** (B_d is the *actual*
  daily weight, not the target).
- A **zero-weight signal month is a hold** — the existing position is kept
  (a fixed-shares engine has no cash leg to park in; liquidating to zero
  shares would permanently zero wealth — documented bug (a) fixed
  2026-10-12).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Canary at exactly 0 | Counts as BAD (≤ 0) |
| Defensive trigger | ANY bad canary (b > 0), not a majority |
| Top-T ranking ties | `Series.nlargest` — **pandas default quicksort; tie order is NOT deterministic** — flagged ambiguity (differs from PAA's universe-order rule) |
| n_risky truncation | `int(6 × (1−CF))` — truncates toward zero (CF=0.5 → exactly 3) |
| Missing MOM among risky | Dropped before ranking (defensive branch only); offense branch ranks with NaNs last implicitly |
| Zero-weight signal | Hold existing position (no liquidation) |

## 7. Gates/filters

- **Canary gate:** VWO/BND-style canary replaced here by VEIEX/VBMFX
  momentum ≤ 0 → defensive rotation to VFISX (partial or full by CF).
- **Sahm gate** (`daa_sahm` only): the defensive regime additionally
  requires the Sahm Rule recession state (§4 Step 2). Research
  (research/beargate_reentry/, Oct 2026): +0.7pp to +3.7pp CAGR across
  the 10 defensive algos, ~80% fewer false defensive months, at the cost
  of halved crisis hit rate.

## 8. Warmup, validity, and start of track record

- `min_history_months = lookback_months = 12` (class-level).
- First live signal: month-end index 12 = 12 months after the first
  all-valid date. The binding ticker is **PCRIX** (inception 2002-07-01)
  → first live month-end **2003-07-31** (`_start_date`).
- `run_daily_direct` maps each signal month to the **last trading day**
  of that calendar month; the track record starts at the first rebalance
  date with non-zero weights; pre-allocation days are trimmed.
- **Panel contract:** DEFAULT — the runner trims to the first common-valid
  date. Benign: the binding ticker (PCRIX) has no pre-trim history, so the
  12-month momentum warmup loses nothing to the trim. No override needed.

## 9. Rebalance schedule and execution timing

- **Monthly, fixed-shares engine** (not Convention-A shift accounting):
  on each rebalance date d (last trading day of the signal month),
  `dollar_alloc = w_target × current_value`;
  `shares = dollar_alloc / px(d)`; thereafter wealth = Σ shares×px and
  `B_d[d] = shares×px(d)/wealth(d)` (actual daily weights, drifting
  between rebalances).
- Because `B_d` holds *realized* daily weights, the runner's
  `(B.shift(1) × (X−1))` accounting reproduces the fixed-shares equity.
- The rebalance executes **at the close of the last trading day** of the
  month on that day's prices (the signal month-end's own observation is
  the last trading day — no intra-month trading).

## 10. Worked example (illustrative, not backtest output)

At month-end T, canary MOMs: VEIEX = −3.2% (bad), VBMFX = +1.1% (good) →
b = 1, CF = 0.5 → defensive. n_risky = int(6 × 0.5) = 3. Top-3 risky by
MOM: VUSTX, PCRIX, VFINX → each gets 0.5/3 ≈ 16.67%; **VFISX gets 50%**.
Mode `daa_sahm`: the same allocation applies only if the Sahm Rule also
signals recession; otherwise the full 100% stays in the top-6 risky
sleeve (each 1/6).

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `daa`: **8.88% CAGR / 1.05 Sharpe / −16.64% MaxDD**
  (2003-07-31 → 2026-10-16).
- `daa_sahm`: **8.82% CAGR / 1.07 Sharpe / −18.05% MaxDD**
  (2003-07-31 → 2026-10-16).

Note: the file header's older validation (6.21%/0.7770/−15.69%,
2008-06-02→2026-10-09) **predates the 2026-10-15 Easy Trading fix and is
superseded**; the Oct 17 run above is post-fix.

## 12. Known deviations

1. **Cash leg:** single VFISX vs the paper's best-of-SHY/IEF/LQD.
2. **Easy-Trading defensive branch** (fixed 2026-10-15 per paper §2):
   previously the (1−CF) sleeve went to defensive bonds (≈100% VFISX);
   now it goes to scaled top-T risky per the paper.
3. **Execution:** fixed-shares monthly engine; the paper describes
   month-end trading — timing matches at monthly granularity.
4. **Sahm-gated modes** are a library extension (Oct 2026), not in
   Keller & Keuning (2018).
5. **Tie-breaking ambiguity (§6):** `nlargest` tie order is not
   deterministic — a builder should impose an explicit rule (e.g.
   universe order, as PAA does).

## 13. Pseudocode

```
INPUT: daily closes for the 11 tickers (runner pre-trimmed to first all-valid date)
M = month_end closes (calendar labels), ffilled
MOM = 12*r1 + 4*r3 + 2*r6 + 1*r12      # simple returns, needs 12 trailing month-ends
B = zeros(months x 11)
for each month-end T at index >= 12:
    b = #{canary in (VEIEX, VBMFX) with MOM(T) <= 0}
    CF = b / 2
    defensive = (b > 0) and (not sahm_gate or SahmTrigger(T))   # Sahm: state through M-1
    if not defensive:
        sel = top 6 risky by MOM(T);  B[T, sel] = 1/6
    else:
        n = int(6 * (1 - CF))
        if n > 0:
            sel = top n risky by MOM(T) (drop NaN);  B[T, sel] = (1 - CF)/n
        B[T, VFISX] += CF
# daily fixed-shares engine:
rebal[ last trading day of month(T) ] = B[T] for each signal month
start = first rebal date with non-zero weights
for each trading day d >= start:
    if d in rebal and rebal[d] sums > 0:
        shares = (rebal[d] * wealth) / px(d)     # rebalance at close
    wealth = sum(shares * px(d));  B_d[d] = shares*px(d)/wealth
# track record: B_d, X_d from start; zero-signal months hold the existing position
```
