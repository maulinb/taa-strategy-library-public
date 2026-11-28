# Implementation Spec — Resilient Asset Allocation (RAA), Keller (2020)

**File:** `strategy_raa4.py` (class `RiskAdjustedAllocation`)
**Source:** Wouter J. Keller (2020), "Resilient Asset Allocation".
**Replication status:** verified replication (paper mode).
**Spec scope:** the paper implementation plus the 7 non-paper variants in
`RAA_MODE_REGISTRY`.
**FILENAME NOTE:** the module's inner docstring header reads
`strategy_raa.py` and the registry comment says "(internal mode:
"raa_paper", registry key: "raa")". The file on disk is
`strategy_raa4.py`; there is NO `strategy_raa.py` in the repo. The filename
`strategy_raa4.py` is authoritative.

## 1. Modes

All 8 modes share the same tickers; they differ only in the defensive-regime
rule (`category`). Registry key `raa` maps to internal mode `raa_paper`.

| Mode | Category | Defensive when… |
|---|---|---|
| `raa` | paper | UE bearish AND canary bearish (paper rule) |
| `raa_gt` | gt | Canary bearish only |
| `raa_ue` | ue | UE bearish only |
| `raa_daa` | daa | Canary bearish only (GT-equivalent; kept as a separate label) |
| `raa_strict` | strict | UE bearish AND canary bearish (same as paper) |
| `raa_loose` | loose | UE bearish OR canary bearish |
| `raa_risky` | risky_only | Never (always the offensive EW5) |
| `raa_cash` | cash_only | Always (always the defensive EW2) |

Only `raa` is the paper replication; `gt/ue/strict/loose/risky/cash` are
documented non-paper extensions.

Plus 3 labeled low-drawdown extension modes (Nov 25, 2026; audit §3) —
NEW modes only, originals untouched (the `gt/ue/daa/loose/cash` modes
are not extended in this batch):

| Mode | Proxy chain | Seam | Label |
|---|---|---|---|
| `raa_ext` | BND ← AGG | 2007-04-10 | SPLICE (same Bloomberg US Aggregate index) |
| `raa_strict_ext` | BND ← AGG | 2007-04-10 | SPLICE (same Bloomberg US Aggregate index) |
| `raa_risky_ext` | BND ← AGG | 2007-04-10 | SPLICE (same Bloomberg US Aggregate index) |

Same parameters as their base modes. The `_ext` modes are NOT
auto-twinned with `_sahm` — they are added after the Sahm loop in the
file. Measured overlap cost AGG vs BND ~0 (audit §3.2: VBMFX vs AGG
−0.01pp/yr; AGG/BND are the same index via two issuers). Earliest track
start 2005-03-31 (runner-verified §8a).

## 2. Universe (exact tickers and roles)

**Risky universe (5):** `QQQ, IWN, IEF, TLT, GLD` (per-algorithm role
`"risky_assets"`).
**Cash sleeve (2):** `IEF, TLT` (per-algorithm role `"cash_assets"` —
already inside the risky universe).
**Canary inputs (2):** `VWO, BND` (required for the canary filter; not held).

Full required panel = 7 tickers (SPY additionally in DATA_SOURCES for
benchmarking). Missing any of the 7 raises `ValueError` (fail loudly).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes (Yahoo; `DATA_SOURCES["yahoo"]` = BND,
  GLD, IEF, IWN, QQQ, SPY, TLT, VWO).
- **Unemployment:** monthly `UNRATE` (FRED), resampled month-end-last and
  forward-filled, aligned to the price month index.
- **Monthly prices:** `prices_daily.resample("ME").last().ffill()` — last
  observed daily close within each calendar month (a trading day), ffill'd.
- **UE publication lag (no lookahead):** `ue_pub = ue_m.shift(1)` — the
  month-end signal uses unemployment as published through the PREVIOUS
  month; `ue_bearish = ue_pub > ue_pub.shift(12)` (current published UE
  above its own 12-months-ago published value).
- **13612W momentum (Keller's):** `(12*r1 + 4*r3 + 2*r6 + 1*r12) / 19` on
  monthly prices (`pct_change` of 1/3/6/12 months).
- **Canary:** bearish if `mom13612W(VWO) ≤ 0` OR `mom13612W(BND) ≤ 0`
  (zero counts as bearish). Early-NaN months are `fillna(False)` —
  **missing signals default to NOT defensive (offensive)** (see §7).
- `ue_rate` is passed as a constructor argument
  (`from_registry(mode, ue_rate)`); `run()` raises `ValueError` if it is
  `None` — RAA cannot run without the unemployment series.

## 4. Signal computation (per month-end T)

1. Build monthly prices; compute UE-bearish flag (with 1-month publication
   lag) and canary-bearish flag as in §3.
2. Paper defensive: `defensive(T) = ue_bearish(T) AND canary_bearish(T)`.
3. Variant rules per the §1 table.
4. **Portfolio:** offensive → equal weight 20% each on
   `QQQ, IWN, IEF, TLT, GLD`; defensive → 50% IEF / 50% TLT. Exact weights
   (1/5, 1/2); every monthly row sums to 1.0 by construction.

## 5. Daily execution (fixed-shares engine with drift)

- `_run_daily_from_monthly`: daily fixed-shares engine — at each daily
  date that is a monthly signal date, shares are set to the month's target
  weights (`shares = (w_target × current_value) / px`); between rebalances
  the recorded daily weights **drift with prices** (`B_d = shares×px / Σ`).
- **EXECUTION-TIMING AMBIGUITY (flagged):** the engine rebalances at the
  monthly signal date itself (same-day, at that date's close) — there is NO
  explicit T+1 shift inside the file. The repo runner's standard
  `B.shift(1)` Convention A would hold these weights one day later than
  the file's own design. The docstring does not resolve this; a
  reimplementation must decide which convention to target and state it.
- `run(S)`: strips early rows via `strip_until_all_tickers_valid(S)` (the
  strategy's own trim — the runner's default panel trim is also fine to
  rely on), then paper path or variant path per `self.mode`.

## 6. Warmup and start of track record

- No explicit `min_history_*` is passed to the constructor (base-class
  default applies).
- The 13612W momentum needs 13 monthly observations; before signals are
  valid, `defensive` is `fillna(False)` → the portfolio sits in the
  offensive EW5. **Early NaN months default to fully risky, not to cash.**
- Reference track record starts **2008-06-02** (for `raa_risky`).
- **Panel contract:** the strategy does NOT override `Algo.prepare_panel` —
  it relies on the runner's default panel (trim-to-common-valid-period),
  and additionally applies `strip_until_all_tickers_valid` inside `run()`.
  The default contract is safe here: the 13-month momentum warmup is
  computed on the monthly resample of the trimmed panel, and the
  fillna(False) convention means no crash on short history.

## 7. Rebalance schedule

- **Rebalance frequency:** monthly, at each month-end in the monthly index
  (fully rebalanced every month; between signals the daily engine drifts).

## 8. Reference results (for validation, not for fitting)

From the file docstring (measured; note these are for `raa_risky`, NOT the
paper mode):

- `raa_risky`: **11.29% CAGR / 1.1655 Sharpe / −22.08% MaxDD**
  (**2008-06-02 → 2026-10-08**).
- Same window: SPY buy-and-hold 11.85% / 0.60 / −50.7%; SPY-200D
  9.79% / 0.78 / −24.4%.
- **No paper-published figure on file** to validate the paper mode against.

### 8a. Extension modes (runner-trial verified Nov 25, 2026)

MaxDD is daily-basis unless stated; the monthly-basis figure follows in
parentheses. All figures total-return legs, window ends 2026-11-23.

- `raa_ext`: **8.87% / 0.96 / −24.04% (−21.82% monthly)**
  (2005-03-31 → 2026-11-23). Proxy chain BND←AGG (SPLICE, seam
  2007-04-10). KNOWN DISCREPANCY: overlap-window dCAGR −0.1257pp (orig
  8.63% vs _ext 8.51%), 42 divergent days, first 2008-02-01 — the
  _ext panel starts Mar 2005, so its 13612W canary momentum on VWO is
  valid from Mar 2006 and bearish in Jan/Mar 2008 → defensive (IEF/TLT)
  in Feb/Apr 2008, while the original's run() strip truncates its VWO
  history to Apr 2007 (BND's inception) so its canary momentum is NaN
  and it stays risk-on; from May 2008 both canaries agree. See the file
  docstring for the mechanism.
- `raa_strict_ext`: **8.87% / 0.96 / −24.04% (−21.82% monthly)**
  (2005-03-31 → 2026-11-23). Same proxy chain, same KNOWN DISCREPANCY
  as `raa_ext` (identical figures — same canary, same months).
- `raa_risky_ext`: **8.64% / 0.92 / −24.04% (−21.82% monthly)**
  (2005-03-31 → 2026-11-23). Proxy chain BND←AGG (SPLICE, seam
  2007-04-10). Overlap window reproduces the original to the digit —
  `raa_risky` never uses the canary, so the swap is pure artifact
  removal.

## 9. Known deviations from the source

- `gt/ue/strict/loose/risky/cash` variants are non-paper extensions
  (documented in the docstring).
- Daily fixed-shares drift engine is an implementation choice for daily
  outputs (the paper is monthly).

## 10. Ambiguity flags

1. **Filename vs header:** file is `strategy_raa4.py`; its docstring says
   `strategy_raa.py`. Filename governs.
2. **Execution timing:** same-day (at signal-date close) in the file's daily
   engine vs the library's Convention A (T+1). Unresolved in code/docs —
   follow the file's engine for the file's own numbers; state the choice.
3. **`raa_strict` == paper rule** (AND), making `strict` and `raa` identical
   in signal logic — intentional per the registry (kept as a label).
4. **NaN-default offensive:** early/partial months with missing momentum or
   UE data are treated as offensive (EW5), never as defensive.
5. **Canary zero rule:** `mom ≤ 0` is bearish (zero counts as bearish),
   while the UE rule is strict `>`.

## 11. Pseudocode

```
INPUT: daily adjusted closes P for QQQ,IWN,IEF,TLT,GLD,VWO,BND; monthly UNRATE U
S = strip_until_all_tickers_valid(P)
M = resample(ME).last().ffill() of S
UE_m = U resampled ME last, ffill, reindexed to M, ffill
ue_pub = UE_m.shift(1);  ue_bear = ue_pub > ue_pub.shift(12)
mom13612W(x) = (12*pct1(x) + 4*pct3(x) + 2*pct6(x) + pct12(x)) / 19
canary_bear = (mom13612W(VWO) <= 0) | (mom13612W(BND) <= 0)
paper_def = ue_bear & canary_bear          # fillna(False) -> offensive early
def(T) = per-mode rule from §1 table
for each month-end T in M:
    if def(T):  w = {IEF: 0.5, TLT: 0.5}
    else:       w = {QQQ:0.2, IWN:0.2, IEF:0.2, TLT:0.2, GLD:0.2}
DAILY (fixed shares): at each signal date d in daily calendar:
    shares = (w(d) * value(d)) / P(d); value(d+1) = shares·P(d+1)
    B_d(d) = shares*P(d)/value(d)   # drifts between rebalances
```
