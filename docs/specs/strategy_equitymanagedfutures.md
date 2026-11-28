# Implementation Spec — Equity + Managed Futures (BestFolio)

**File:** `strategy_equitymanagedfutures.py` (class `EquityManagedFutures`)
**Source:** BestFolio Research (2026), "Equity + Managed Futures (BestFolio
card)", https://bestfolio.app/strategies/equity-managed-futures (TAA
Scoreboard September 2026 batch).
**Replication status:** labeled reconstruction — the card does not publish
the fixed weights (60/20/20 and 50/25/25 are our assumptions; 70/30 is
scoreboard-inferred).
**Spec scope:** the `EquityManagedFutures` implementation and all 3 modes in
`EQUITYMF_MODE_REGISTRY`.

## 1. Modes

| Mode | Weights | Status |
|---|---|---|
| `equitymf_standard` | 60% VTI / 20% KMLM / 20% GLD | ASSUMED — conventional equity-plus-diversifiers split; the card does not publish weights |
| `equitymf_50_25_25` | 50% VTI / 25% KMLM / 25% GLD | Sensitivity variant (assumed) |
| `equitymf_70_30` | 70% VTI / 30% KMLM, no gold | INFERRED from the Sep-2026 scoreboard (see §12), NOT published — a hypothesis, not a spec |

Per-mode tickers (roles): `equity` = VTI, `mf` = KMLM (chained, §7),
`gold` = GLD (standard and 50/25/25 only). `run()` deliberately does NOT
strip by all-tickers-valid — the MF chain spans KMLM/RYMFX across the
cutoff, and `compute_valid_start_date` defines the effective start.

## 2. Universe (exact tickers and roles)

- `VTI` — equity leg (role `equity`).
- `KMLM` — managed-futures leg (role `mf`); pre-2020-12-02 via the RYMFX
  ×1.2 stand-in chain (§7).
- `GLD` — gold diversifier (role `gold`; standard and 50/25/25 modes only).
- `RYMFX` — the MF stand-in ticker (chain only, never a portfolio holding).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return (adjusted) closes for VTI, KMLM, RYMFX,
  GLD as needed by the mode.
- **No signals, no indicators, no external macro inputs.** This is a fixed
  allocation; the only "timing" is the monthly rebalance calendar (actual
  last trading day of each calendar month, via month-end grouping).
- **No lookahead by construction:** weights are constant.

## 4. Signal computation

None — there is no signal. The "signal" is the fixed target-weight vector
from the mode registry, tiled at every month-end.

## 5. Portfolio construction

**Step 1 — build the managed-futures series** (§7): a single continuous
daily series labeled with the `mf` ticker (KMLM), chaining RYMFX ×1.2
before 2020-12-02.

**Step 2 — monthly target weights:** at each month-end of the frame
(other legs + MF series), the target is exactly the mode's fixed weight
vector (e.g. standard: VTI 0.60, KMLM 0.20, GLD 0.20). `np.tile` of the
weight vector across all month-ends.

**Step 3 — daily weights:** forward-fill the monthly targets to trading
days, then `.shift(1)` — the execution lag is **baked into B inside
`run_daily_direct`** (see §9 caveat).

**Weight invariant:** every active daily row sums to exactly 1.0 (checked
to 1e-10; hard `RuntimeError` otherwise).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| MF chain cutoff boundary | KMLM rows with index ≥ 2020-12-02; RYMFX-scaled rows with index < 2020-12-02 — no overlap by construction |
| Duplicate dates in the chain concat | Keep first (`~index.duplicated(keep="first")`) |
| Missing MF data | `ValueError("No managed-futures data (KMLM/RYMFX)")` if neither leg is present; a missing single leg is silently skipped (chain degrades to the available leg) |
| Missing equity/gold leg | `ValueError` listing the missing assets |

## 7. Managed-futures stand-in chain

The card's own stand-in: before 2020-12-02, KMLM did not exist, so the
series uses RYMFX (Rydex Managed Futures mutual fund) with returns scaled
×1.2:
1. r_rymfx = daily pct-change of RYMFX × 1.2 (returns are scaled, not
   prices).
2. Rebuild a price series: scaled = cumprod(1 + r_rymfx) × first RYMFX
   price; keep dates < 2020-12-02.
3. KMLM part: KMLM closes on dates ≥ 2020-12-02.
4. Concatenate, sort, dedupe (keep first).
`compute_valid_start_date` = max(first valid MF-chain date, first valid
date of each other leg). Real mutual-fund data — no backfill invention.

## 8. Warmup, validity, and start of track record

- **No indicator warmup** (`min_history_months=1`): the strategy goes live
  at the first date all legs (via the MF chain) have data.
- In the Oct 17 runner output the track record starts 2021-01-01 for all
  three modes (KMLM inception Dec 2020 binds the runner panel; RYMFX was
  not usable in that panel). The strategy's own design (the §7 chain)
  would start earlier when RYMFX is present — the file's own yfinance
  validation runs 2007-02-22 → 2026-10-08.
- **Panel contract (Oct 18, 2026):** DEFAULT — the runner may trim to the
  common valid period. There are no rolling indicators, so trimming strips
  no warmup history (pre-trim bucket (a)). Caveat: the trim truncates the
  §7 chain's reach to the panel's start — the chain can only extend
  history when RYMFX is actually present in the panel. No `prepare_panel`
  override; no code follow-up pending.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, to the fixed target weights. Fully
  rebalanced every month whether or not weights drifted.
- **Signal → execution:** `run_daily_direct` bakes the one-day execution
  lag into B itself (`ffill().shift(1)`) — this strategy is NOT
  Convention-A. **Caveat (needs review):** the runner's canonical path
  computes returns as `(B.shift(1) × (X − 1))`, which applies a SECOND
  one-day lag on top of the baked-in one — a 2-trading-day execution lag
  under the runner vs the 1-day lag the code intends. The file's own
  `main()` smoke test applies yet another `B.shift(1)`. A builder
  reimplementing from this spec should pick exactly one execution lag.
- **Between signals:** weights held constant daily; no intra-month trading.

## 10. Worked example

`equitymf_standard` at any month-end T: w_VTI = 60%, w_KMLM = 20%,
w_GLD = 20%. The MF series value on T comes from KMLM if T ≥ 2020-12-02,
else from the RYMFX ×1.2 chain. Weights take effect the next trading day
(per the baked-in shift) and are held all month. `equitymf_70_30`:
w_VTI = 70%, w_KMLM = 30%, no gold leg.

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv` — the Oct 17, 2026 full-library run
(file written 2026-10-18). All three rows start 2021-01-01 (runner panel
trim; KMLM inception binds):

| Mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `equitymf_standard` | 2021-01-01 → 2026-10-16 | 13.01% | 1.170 | −12.63% |
| `equitymf_50_25_25` | 2021-01-01 → 2026-10-16 | 12.77% | 1.247 | −10.88% |
| `equitymf_70_30` | 2021-01-01 → 2026-10-16 | **inf (CORRUPT)** | — | 0.00% |

**`equitymf_70_30`'s CSV row is a corrupt equity curve** (infinite CAGR,
0% MaxDD) — do not use it as a baseline; flagged for a strategy-bug
ticket. The file's own yfinance validation (2007-02-22 → 2026-10-08, with
the RYMFX chain): `equitymf_standard` 9.18% / 0.63 / −38.63%; Sep-2026
+0.67% vs scoreboard +0.70%; YTD-2026 +15.14% vs scoreboard +14.90% —
excellent agreement for the 70/30 inferred variant.

## 12. Known deviations from the paper / write-up

1. **Weights are ASSUMED:** the BestFolio card does not publish the fixed
   weights. Standard = 60/20/20 (conventional split); 50/25/25 is a
   sensitivity variant.
2. **`equitymf_70_30` is INFERRED, not published:** with Sep-2026
   component returns (VTI −0.78%, KMLM +3.98%, GLD −6.75%) and YTD-2026
   (VTI +12.58%, KMLM +19.81%, GLD −3.90%), the scoreboard's Sep +0.7% /
   YTD +14.9% solve to ~69/31 VTI/KMLM with ~0% gold (any material GLD
   weight breaks September). 70/30 reproduces Sep +0.65% and YTD +14.75%.
   A hypothesis, not a spec.
3. **Execution lag:** the card is silent; the code bakes a 1-day lag into
   B, and the runner adds another (§9 caveat).

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P with VTI, KMLM, [RYMFX], [GLD]
# 1. MF chain (the mf ticker label)
mf = empty
if KMLM in P:      mf += KMLM closes on dates ≥ 2020-12-02
if RYMFX in P:     r = pct_change(RYMFX) × 1.2
                   scaled = cumprod(1 + r) × first RYMFX price, dates < 2020-12-02
                   mf += scaled
if mf empty:  raise ValueError
mf = concat, sort, dedupe(keep first)
# 2. fixed monthly targets
frame = P[other legs] + mf (labeled with the mf ticker)
M = last trading day of each month in frame
B_m[T] = mode's fixed weight vector for every T in M      # np.tile
# 3. daily (execution lag BAKED IN — not Convention A)
B_d = ffill(B_m to trading days).shift(1)
X_d = frame pct_change gross returns from compute_valid_start_date
assert active rows sum to 1.0 (tol 1e-10)
# NOTE: the runner's canonical (B.shift(1) × (X−1)) would add a second lag — see §9
```
