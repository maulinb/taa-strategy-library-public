# Implementation Spec — Consensus Canary (5-layer drawdown-avoidance)

**File:** `strategy_consensus_canary.py` (class `ConsensusCanary`)
**Source:** Original research (Oct 2026) — synthesis of McCracken & Ng
(2016, FRED-MD), Berge (2015), Chauvet & Piger (2008), Sahm (2019), and
recent ML-recession literature. No single paper prescribes this system;
every threshold is the author's spec (flagged A1–A8 in the file).
**Replication status:** original research (not a replication).
**Spec scope:** both registry modes, `consensus_full` and
`consensus_slow`.

## 1. Modes

| Mode | `variant` | Layers active |
|---|---|---|
| `consensus_full` | `full` | 1 (slow) + 2 (medium) + 3 (fast, incl. daily VIX overlay) + 4 (confirmation latch) + 5 (severity cap) |
| `consensus_slow` | `slow` | 1 + 2 + 4 only (no fast whipsaw, no severity cap) |

Per-mode registry entries (both modes share the ticker roles):

| Mode | `tickers.equity` | `tickers.cash` | label |
|---|---|---|---|
| `consensus_full` | `SPY` | `BIL` | Consensus Canary (5-layer: slow+medium+fast+confirm+severity) |
| `consensus_slow` | `SPY` | `BIL` | Consensus Canary (slow: layers 1+2+4, no fast whipsaw) |
| `consensus_full_ext` | `SPY` | `TBILL` | Consensus Canary (5-layer: slow+medium+fast+confirm+severity), DTB3-accrued cash |

Both modes: monthly SPY weight ∈ {0.0, 0.5, 1.0}; remainder to BIL.
Weights always sum to 1.0 (hard `RuntimeError` otherwise).

## 2. Universe (exact tickers and roles)

**Traded:** `SPY` (equity leg), `BIL` (defensive cash leg).
`self.investable = ["BIL", "SPY"]` (sorted).

**Signal-only (never traded):**
- `^VIX` — monthly month-end level (from yfinance) for Layer 5; daily
  closes (from yfinance, separate download) for the Layer-3 daily spike
  overlay (`full` mode only).
- FRED-MD monthly series from the frozen panel
  `data/fredmd_current.csv` (1959–2024-07): `M2REAL`, `WPSID62`,
  `PERMIT`, `CLAIMSx`, `AMDMNOx`, `AAA`, `BAA`, `GS10`, `TB3MS`,
  `UNRATE`, `INDPRO`, `PAYEMS`, `RPI`, `CMRMTSPLx`.

`run()` strips the handed price panel to the first date on which the
panel's tickers are all valid (`strip_until_all_tickers_valid`); the
binding ticker is **BIL** (incepted 2007-05-30).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for SPY and BIL. Used only for the
  monthly signal grid and return computation — the votes come from the
  macro panel.
- **Macro panel:** `_load_panel()` reads `data/fredmd_current.csv`
  (via `ensure_cache`), index → `Period[M]`, deduped. It then attempts
  to extend each FRED-MD series to the present via
  `load_fred_with_fallback` (silent no-op when FRED is offline — which
  is the case in the reference environment, so the panel is used
  frozen). VIX month-end is attached from a yfinance `^VIX` download
  (fallback: the panel's `VIXCLSx` column). The frame is then trimmed
  to the last month with full macro coverage (`last_good`); months
  past that have no votes.
- **Publication lag:** **1-month lag on ALL monthly macro series.**
  Votes are computed on the panel and then `.shift(1)` — the vote row
  used at month-end T is built from macro data through month T−1.
  (The file notes the framework adds the standard 1-day execution lag
  on top.)
- **Signal calendar:** month-ends of the (stripped) price panel
  (`groupby(Period[M]).tail(1)`).

## 4. Signal computation (per signal month-end T)

Votes are binary (0/1) unless noted. All transforms are trailing-only.
`_zscore(s, 24)` = (s − 24m rolling mean) / 24m rolling std.

**Layer 1 — SLOW (4 votes):**
- `curve_inv` = 1 iff `GS10 − TB3MS < 0` (yield curve inverted)
- `permits_weak` = 1 iff `_zscore(PERMIT, 24) < −1`
- `m2_weak` = 1 iff `_zscore(M2REAL.pct_change(12), 24) < −1`
- `ppi_hot` = 1 iff `WPSID62.pct_change(12) > rolling-24m 75th pct of itself`
- `L1` = sum of the 4

**Layer 2 — MEDIUM (3 votes):**
- `claims_up` = 1 iff `_zscore(CLAIMSx, 24) > 1`
- `orders_down` = 1 iff `AMDMNOx.pct_change(3) < 0`
- `credit_wide` = 1 iff `_zscore(BAA − AAA, 24) > 1`
- `L2` = sum of the 3

**Layer 3 — FAST (monthly leg; `full` only):**
- `credit_spike` = 1 iff `(BAA−AAA).diff(1) > trailing-24m 90th pct of
  (BAA−AAA).diff(1)`
- `L3` = `credit_spike` (the VIX fast leg is a *daily* overlay, §9)

**Layer 4 — CONFIRMATION (with hysteresis latch):**
- `sahm` = `UNRATE.rolling(3).mean() − UNRATE.rolling(12).min()`
  (note: 12-month minimum of the **raw monthly** UNRATE, not of the
  3-month average — see §12.3)
- `sahm_trig` = 1 iff `sahm ≥ 0.5`
- `cp_down` = count of {PAYEMS, INDPRO, RPI, CMRMTSPLx} with
  `pct_change(3) < 0`; `cp_trig` = 1 iff `cp_down ≥ 3`
- `uer_up` = 1 iff `UNRATE.pct_change(3) > 0`
- **Latch** (iterated chronologically over month-ends): `on = True`
  when `sahm_trig == 1` or `cp_trig == 1`; once on, it releases only
  when `sahm < 0.3` **and** `uer_up != 1` (Sahm must fade *and*
  unemployment must have stopped rising — the "late-2002 trap" guard).
  Missing `sahm` (NaN) can never release the latch.

**Layer 5 — SEVERITY (`full` only):**
- `vix_severe` = 1 iff monthly VIX > 30

**Vote → SPY weight (evaluated in this order; first match wins):**

```
if vote row missing or L1 is NaN:      spy_w = 0.0   # warmup/blind → defensive
elif latch on (L4 confirmed):          spy_w = 0.0
elif L1 + L2 >= 3:                     spy_w = 0.0
elif variant == "full" and L3 >= 1:    spy_w = 0.5   # fast de-risk
else:                                  spy_w = 1.0
if variant == "full" and vix_severe == 1 and spy_w > 0.5:
    spy_w = 0.5                                      # L5 severity cap
row[SPY] = spy_w; row[BIL] = 1.0 - spy_w
```

Note the L5 cap can only *reduce* exposure (it fires only when
`spy_w > 0.5`, i.e. on the 1.0 branch).

## 5. Portfolio construction (per signal date T)

- Monthly target weights as computed in §4; `BIL` gets the residual.
- Weights are forward-filled to daily between month-ends.
- **Daily VIX spike overlay (`full` mode only, in `run_daily_direct`):**
  downloads daily `^VIX` from yfinance (from 1999-01-01), reindexes to
  the trimmed price index (ffill), computes
  `spike = (VIX > trailing-63d 90th pct).shift(1)` (causal: close-T
  signal applies to T+1), then
  `SPY_w = min(SPY_w, 0.5 if spike else 1.0)`, `BIL_w = 1 − SPY_w`.
  It only de-risks, never adds risk. If the download fails, a warning
  is printed and **no cap is applied** (silent degradation — §12.4).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| All vote binarizations | Strict inequalities (`< 0`, `< −1`, `> 1`, `≥ 0.5`, `> 30`, `≥ 3`) as listed in §4 |
| `L1+L2` trigger | `≥ 3` (exactly 3 fires) |
| `cp_trig` | `cp_down ≥ 3` (exactly 3 fires) |
| Latch release | Requires **both** `sahm < 0.3` and `uer_up != 1` |
| Missing vote row / `L1` NaN | 100% BIL (defensive by default, not an error) |
| Daily VIX overlay | `min()` — only reduces SPY weight |

## 7. Gates/filters

- **Layer 4 latch** is the confirmation gate: slow/medium votes alone
  (L1+L2 ≥ 3) send the portfolio to BIL without it; the latch is an
  independent, stickier path to 100% BIL (§4).
- **Layer 5** (`full` only) is a sizing cap, not a trigger.
- There is no re-entry confirmation beyond the latch-release rule.

## 8. Warmup, validity, and start of track record

- **Macro warmup is external:** the votes need ~40 months of FRED-MD
  history (24m z-score/percentile windows + 12m changes + 1m lag);
  `__init__` sets `min_history_months=40`. This warmup lives in the
  frozen FRED-MD panel (starts 1959), **not** in the price panel.
- `compute_valid_start_date` = max(first month with non-NaN `L1`/`L2`,
  first price-panel date). In practice the price panel binds (BIL).
- Months with no vote row (before macro warmup, or **after the frozen
  panel ends, ~2024-07**) get 100% BIL by the warmup/blind rule. The
  reference run is therefore 100% BIL from Aug 2024 onward.
- The reported track record starts at the first valid month-end
  (2007-05-30 for `consensus_full`, 2007-05-31 for `consensus_slow` in
  the reference data — a 1-day data-availability quirk, §12.5).
- **Panel contract (Oct 18, 2026): DEFAULT — runner pre-trim to the
  common valid period is benign.** Rationale: every history-dependent
  input (the 40-month macro warmup, the 63-day VIX window, the Sahm
  12-month minimum) is computed from the independently loaded FRED-MD
  panel / yfinance VIX, never from the runner's price panel, which
  supplies only the SPY/BIL return series and the month-end grid. The
  code's own `strip_until_all_tickers_valid` in `run()` reproduces the
  runner trim. **No code follow-up needed.**

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. The full monthly weight frame is
  recomputed every month-end (the latch state carries across months).
- **Signal → execution:** the month-end-T signal is decision-aligned
  and takes effect on the next trading day (T+1) via the runner's
  `B.shift(1)`. The daily VIX overlay is already causal (`.shift(1)`
  inside).
- **Between signals:** monthly weights forward-filled daily; the VIX
  overlay can only trim the daily SPY weight intra-month, never raise
  it.

## 10. Worked example

At month-end T (using votes lagged to T−1), suppose:
`curve_inv=1, permits_weak=1, m2_weak=0, ppi_hot=1` → L1 = 3;
`claims_up=1, orders_down=0, credit_wide=1` → L2 = 2;
`credit_spike=0` → L3 = 0; `sahm=0.42` → `sahm_trig=0`,
`cp_down=2` → `cp_trig=0`; latch currently off; monthly VIX = 22.

- L4 not latched. L1+L2 = 5 ≥ 3 → `spy_w = 0.0`.
- Portfolio: 100% BIL, effective next trading day, held until the next
  month-end (unless the daily VIX overlay fires — here VIX 22 < 30 and
  no spike assumed, so no change).

If instead L1+L2 = 2, L3 = 1 (`full` mode): `spy_w = 0.5` → 50% SPY /
50% BIL. If monthly VIX were 35, the L5 cap would hold it at 0.5
(no change); on the 1.0 branch it would cut 1.0 → 0.5.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `consensus_full`: **7.28% CAGR / 0.715 Sharpe / −19.84% MaxDD**
  (2007-05-30 → 2026-10-16)
- `consensus_slow`: **7.21% CAGR / 0.519 Sharpe / −33.72% MaxDD**
  (2007-05-31 → 2026-10-16)

**History / context:** the docstring's standalone validation
(6.30% / 0.65 / −19.84%, 2000-01 → 2024-07) used the `main()` harness
with a synthetic pre-2007 BIL proxy and a panel truncated at 2024-07;
the library run uses real BIL only and extends past the frozen macro
panel (100% BIL from Aug 2024 by the blind rule). Figures above are
the library-run reference.

## 12. Known deviations / code observations

1. **Original research, not a replication.** All thresholds are the
   author's spec (A1–A8), deliberately equal-weighted to avoid
   overfitting ~10 recessions.
2. **Non-standard Sahm variant:** `sahm = 3m avg UNRATE − 12m min of
   raw monthly UNRATE`. The canonical Sahm rule uses the 12-month
   minimum of the *3-month average*; the code's version subtracts a
   (weakly lower) minimum, so it triggers slightly earlier/easier.
   A builder must replicate the code as written.
3. **Frozen macro panel:** votes end ~2024-07 (FRED offline in this
   environment); every month after that is 100% BIL by the blind
   rule. Reference results from Aug 2024 onward are a BIL holding,
   not a canary signal.
4. **Runtime yfinance dependencies:** both the monthly VIX level and
   the daily VIX overlay download `^VIX` at run time. If the daily
   download fails, the overlay is silently skipped (warning printed,
   no cap). Results can shift if Yahoo revises VIX history.
5. **1-day start-date quirk:** `consensus_slow` starts 2007-05-31 vs
   `consensus_full` 2007-05-30 in the reference CSV despite identical
   ticker roles — a data-availability artifact of the strip, not a
   logic difference.
6. Pre-2007 BIL proxying (TB3MS-implied) exists **only** in the
   `main()` validation harness, never in the strategy path.

## 13. Pseudocode

```
INPUT: daily price panel P for [SPY, BIL]; frozen FRED-MD panel F (Period[M])
V = binarized votes from F (§4: L1, L2, L3, sahm, sahm_trig, cp_trig, uer_up, vix_severe)
V = V.shift(1)                                   # 1-month publication lag
M = month-ends of the stripped price panel
on = False                                       # L4 latch
for each month-end T in M (chronological):
    r = vote row for T (None if T beyond panel coverage)
    if r is None or isnan(r.L1):  spy_w = 0.0; emit; continue
    if r.sahm_trig == 1 or r.cp_trig == 1:  on = True
    elif on and notna(r.sahm) and r.sahm < 0.3 and r.uer_up != 1:  on = False
    if on:                    spy_w = 0.0
    elif r.L1 + r.L2 >= 3:    spy_w = 0.0
    elif full and r.L3 >= 1:  spy_w = 0.5
    else:                     spy_w = 1.0
    if full and r.vix_severe == 1 and spy_w > 0.5:  spy_w = 0.5
    emit (SPY: spy_w, BIL: 1 - spy_w) for T
forward-fill monthly weights to daily
# full mode only — daily VIX overlay (causal):
vxd = daily ^VIX (yfinance), reindexed to price index, ffill
spike = (vxd > rolling-63d 90th pct).shift(1).fillna(False)
SPY_w = min(SPY_w, where(spike, 0.5, 1.0)); BIL_w = 1 - SPY_w
runner shifts B by 1 trading day (T+1 execution)
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```

## _ext modes (Nov 25, 2026 — low-drawdown batch D2)

Held BIL cash legs are replaced by the synthetic DTB3-accrued T-bill series
(`TBILL`, built from FRED DTB3 via `load_fred_with_fallback(force_local=True)`,
monthly rate DTB3%/12 spread geometrically across trading days, PIT-fixed;
same construction as `strategy_shu_jump.py`). Signals, thresholds and
allocations are identical to the originals; the only changes are the cash
leg (and, where noted, same-index fund swaps). Originals untouched.
All figures are total-return legs from the trial-2 FILE_FILTER grading run
(end 2026-11-23); overlap is the overlap-window (original's window) CAGR
difference vs the original's throttled runner figure.

| Mode | Window | CAGR / Sharpe / MaxDD-d | Overlap dCAGR | Notes |
|---|---|---|---|---|
| `consensus_full_ext` | 1993-01-29->2026-11-23 | 9.25% / 0.8713 / -19.90% | +0.05pp | No discrepancy. |
