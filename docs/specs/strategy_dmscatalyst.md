# Implementation Spec — DMS Catalyst (macro-regime ETF strategy)

**File:** `strategy_dmscatalyst.py` (class `DMSCatalyst`)
**Source:** Randy Harris / Dual Momentum Systems (2026), "Catalyst:
Macro Regime ETF Strategy".
URL: https://dualmomentumsystems.com/strategies/catalyst.
DMS reports (May 2003 → Oct 2026, net of friction): Catalyst 23.9%
CAGR / −14.4% MaxDD / UPI 4.85. Local snapshot:
`docs/literature/web/dmscatalyst-dualmomentum/paper-page.pdf`.
**Replication status:** verified replication.
**Spec scope:** the `DMSCatalyst` implementation and its single registry
mode `catalyst_base` (growth × inflation 6-regime table, XLE circuit
breaker, rebalance on regime change or 10pp drift).

## 1. Modes

`CATALYST_MODE_REGISTRY` holds exactly one mode. Modes are NEVER
collapsed — the single mode's full parameter table:

| Parameter | Value |
|---|---|
| Mode key | `catalyst_base` |
| Label | DMS Catalyst (base, unleveraged) |
| Growth axis | IWB month-end close vs 8-month SMA (strictly above = Up) |
| Inflation level | 5Y breakeven (FRED T5YIE) vs 2.0% (strictly above = high) |
| Inflation direction | breakeven vs 3 months ago (strictly above = rising) |
| Drift tolerance | 10pp |
| Circuit breaker | −15% from XLE stretch high → CAOS; re-enter within 10% of high |
| Ticker roles | growth=IWB, energy=XLE, tech=QQQ, gold=SGOL, commodities=PDBC, managed_futures=DBMF, tail_hedge=CAOS |
| Citation | Dual Momentum Systems; IWB vs 8m SMA growth axis; 5Y breakeven vs 2% + 3m direction inflation axis; 6-regime allocation table (XLE/QQQ/SGOL/PDBC/DBMF/CAOS) |

## 2. Universe (exact tickers and roles)

| Role | Ticker |
|---|---|
| growth (axis input; never held directly) | IWB |
| energy | XLE |
| tech | QQQ |
| gold | SGOL |
| commodities | PDBC |
| managed_futures | DBMF |
| tail_hedge | CAOS |

`investable` = the 6 holdable tickers (sorted); `all_assets` adds IWB
(the axis input). The strategy is always 100% in 1–2 positions — no
cash sleeve. Missing ticker → downstream failure (fail loudly).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (split- and dividend-adjusted).
- **Signal calendar:** month-end — actual last trading day of each
  calendar month.
- **5Y breakeven:** FRED T5YIE, month-end. Loaded from
  `data/fred_t5yie.csv` in offline/snapshot mode; on live runs fetched
  from `https://fred.stlouisfed.org/graph/fredgraph.csv?id=T5YIE` and
  cached to that CSV (A1 — the FRED API/pandas_datareader path is
  unreliable in this environment). Values are month-end
  `tail(1)`-resampled and forward-filled onto the price-month index.
- **`DATA_SOURCES`:** Yahoo
  (`CAOS, DBMF, IWB, PDBC, QQQ, SGOL, XLE`); CSV
  (`data/fred_t5yie.csv`); no FRED API.
- **Point-in-time:** growth axis uses closes ≤ T; inflation axis uses
  breakeven readings ≤ T. No revisions are modeled.
- **Binding tickers:** CAOS/DBMF/PDBC (real-ETF window from CAOS
  inception; DMS's 2003 start uses proxies — A2).

## 4. Signal computation (per signal month-end T)

**Step 1 — growth axis:**

sma8(T) = mean of IWB month-end closes over the 8 month-ends ending at
T (inclusive)
growth_up(T) = C_IWB(T) > sma8(T)  (strict; A1 uses the standardized
weighted measure only for the summary — the code uses the 8m SMA)

**Step 2 — inflation axis:**

- `level_high(T) = be_m(T) > 2.0` (strict; be_m = month-end T5YIE)
- `rising(T) = be_m(T) > be_m(T − 3 months)` (strict; A: 3-month
  direction)

Warmup is gated on the **inputs**, not the booleans: if the 8m SMA is
undefined, or the breakeven level or its 3-month-ago value is
undefined → zero weights. (The booleans themselves are never NaN — a
comparison against NaN is False — so testing them could never fire;
fixed 2026-11-14, #6. The first 7 months previously ran on a false
"growth down" default.)

**Step 3 — regime allocation table** (`_allocation`; keys are
`(growth_up, level_high, rising)`):

| Growth | Level | Direction | Allocation |
|---|---|---|---|
| Up | Above 2% | Rising | XLE 100% (Reflation) |
| Up | Above 2% | Falling | XLE 50% / QQQ 50% (Cooling) |
| Up | Below 2% | either | QQQ 100% (Goldilocks) |
| Down | Above 2% | Rising | SGOL 1/3 / PDBC 1/3 / DBMF 1/3 (Stagflation) |
| Down | Above 2% | Falling | SGOL 17% / PDBC 17% / DBMF 17% / CAOS 49% (Fading inflation) |
| Down | Below 2% | either | CAOS 100% (Disinflation) |

Weights: 0.17+0.17+0.17+0.49 = 1.00 exactly.

**Step 4 — XLE circuit breaker** (only when the target is outright
XLE and a position already exists):

- Track the stretch high: on regime change reset `xle_high` to the
  current XLE month-end close; otherwise `xle_high = max(xle_high,
  current)`.
- `dd = XLE(T)/xle_high − 1`. If not tripped and `dd ≤ −0.15` →
  `breaker_on = True`. If tripped and `XLE(T) ≥ xle_high × 0.90` →
  `breaker_on = False`.
- While tripped: target = 100% CAOS (overrides the regime table).
- The breaker resets (off) in any non-outright-XLE regime. Never
  triggered in DMS's 23-year history — implemented but dormant (A4).

**Step 5 — drift-aware holdings (month loop):**

- First valid month: `holdings = target`.
- Subsequent: `holdings *= (1 + monthly_returns(T)[investable])`;
  renormalize to sum 1 (if sum ≤ 0, skip the division — then the check
  below resets it).
- Rebalance (reset to target) if the regime key changed OR
  `max |holdings − target| > 0.10` (A3, evaluated at month-ends).

## 5. Portfolio construction (per signal month-end T)

- The drifted `holdings` vector over the 6 investable tickers (1–2
  non-zero by target design; drift can leave small residual weights —
  the 10pp band keeps them bounded).
- No cash sleeve; always 100% invested per the regime table (or the
  breaker override).
- **Weight invariant:** rows sum to 1.0 on valid months
  (renormalization every month); warmup months emit zero weights.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Growth test | Strict `>`; close == SMA8 counts as Down |
| Inflation level | Strict `> 2.0`; exactly 2.00% counts as low |
| Inflation direction | Strict `> be(T−3m)`; flat counts as falling |
| Circuit-breaker trip | `dd ≤ −0.15` (non-strict); re-entry at `≥ 90%` of stretch high (non-strict) |
| "Either" direction rows | Direction ignored when level is below 2% (Goldilocks/Disinflation) |
| Regime table | Exhaustive — all 8 (up/down × high/low × rising/falling) combos map to the 6 rows above |

## 7. Macro-regime engine (strategy-specific mechanism)

Two independent axes (growth × inflation) classify the economy each
month-end; the 6-cell table concentrates into the 1–2 assets built for
that regime. The design has no partial defensive posture — Down+low
inflation is 100% tail hedge (CAOS), Up+high+rising is 100% energy
(XLE). Turnover is throttled two ways: rebalance only fires on a regime
change or >10pp drift (holdings otherwise compound), and the XLE
circuit breaker (dormant per DMS) would force a CAOS rotation on a −15%
energy drawdown mid-stretch. Regime identification is the known hard
part — real-time dating lags and whipsaws in transitions (see the file
header's DRAWDOWN ANATOMY on 2021–2022).

## 8. Warmup, validity, and start of track record

- **Warmup:** 8 IWB month-ends for the SMA; 3+ months of breakeven for
  the direction leg; warmup is gated on the inputs (SMA / breakeven /
  3m-ago breakeven undefined → zero weights, no position — the booleans
  are never NaN, so testing them cannot fire; fixed 2026-11-14, #6).
  `first_active` trims leading zero rows.
- `run()` calls `strip_until_all_tickers_valid` on all 7 assets, then
  computes on the stripped panel.
- Reference track record starts **2023-10-31** (CAOS inception
  2023-03-06 + 8-month SMA warmup binds), positions effective next
  trading day. Fixed 2026-11-14 (#6): was **2023-03-31** — the warmup
  guard was dead code (comparisons against NaN are False, never NaN),
  so the first 7 months ran on a false "growth down" default.
- **Panel contract (Oct 18, 2026):** DEFAULT — trim to the common valid
  period. The trim cuts IWB history before CAOS inception, so the 8m
  SMA is undefined for the first 7 months; those months are warmup-gated
  to zero (on the SMA/breakeven inputs — fixed 2026-11-14, #6; the old
  boolean-NaN guard never fired) and trimmed by `first_active`, so the
  track record only starts once signals are valid (2023-10-31). Trim is
  legitimate and benign (bucket (a)). No `prepare_panel` override; no
  code follow-up needed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** event-driven — on regime change or >10pp
  drift; otherwise holdings compound (buy-and-hold drift between
  events).
- **Signal → execution (Convention A):** the month-end regime is
  recorded at T; the runner's `B.shift(1)` makes it effective the next
  trading day — no lookahead. (Pre-2026-10-12 inner `.shift(1)`
  double-lagged signals to T+2 in the runner; removed in the timing
  workstream batch 1/3.)
- **Daily returns accounting:** Σ_i w_i(d−1) × (P_i(d)/P_i(d−1)),
  weights shifted one trading day against gross returns.

## 10. Worked example

At month-end T: IWB close above its 8m SMA (growth Up ✓); T5YIE =
2.6% (> 2.0, high ✓) and 2.6% > 2.3% three months ago (rising ✓) →
Reflation → target XLE 100%. Previous month was also Reflation with
drifted holdings XLE 100% (drift check: |1.0 − 1.0| = 0 < 0.10, no
regime change) → hold XLE 100%.
If instead T5YIE = 2.6% but falling (2.6% < 2.9% three months ago) →
Cooling → target XLE 50% / QQQ 50%; regime key changed → rebalance to
exactly 50/50 effective next trading day. If the breaker had tripped
mid-stretch (XLE −15% from stretch high), the target would be CAOS
100% regardless of the table.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`),
post-Oct-12/13 timing fixes:

- `catalyst_base`: **21.98% CAGR / 1.36 Sharpe / −14.34% MaxDD**
  (2023-10-31 → 2026-11-10) — runner trial on branch
  fix/dmsblends-qc-trim, frozen Nov 10, 2026 snapshot. Was 23.59% /
  1.62 / −14.34% (2023-03-31 → 2026-10-16) before the Nov 14, 2026
  #6 warmup-guard fix; the old window included 7 false-defensive
  warmup months.

DMS published (May 2003 → Oct 2026, proxy histories, net of friction):
23.9% CAGR / −14.4% MaxDD / UPI 4.85. The file header's validation
(21.99%/1.49/−14.34%, 2023-04-03 → 2026-10-09) predates the timing
fixes — use the Nov 14 trial figures above (the Oct 17 library figures
predate the warmup-guard fix). MaxDD matches DMS to 0.06pp despite the
3.5Y vs 23Y window gap; the window is too short for full source
validation — treat as provisional. SHORT HISTORY: Sharpe 1.36, SE ~ 0.80,
95% CI includes zero.

## 12. Known deviations from the paper / write-up

1. **A1:** breakeven = FRED T5YIE month-end via `data/fred_t5yie.csv`
   (fetched from fredgraph.csv on live runs; the FRED API path is
   unreliable in this environment).
2. **A2:** real-ETF window only (CAOS 2021, DBMF 2019, PDBC 2014
   constrain the start); DMS's 2003 start uses reconstructed proxies.
3. **A3:** 10pp drift check evaluated at month-ends.
4. **A4:** circuit breaker tracked per XLE holding stretch; dormant
   historically per DMS.
5. **Execution:** month-end signals effective next trading day
   (library no-lookahead convention).
6. **Nov 14, 2026 (#6) warmup-guard fix:** the `pd.isna(gu)` guard could
   never fire (comparisons against NaN are False); the guard now tests
   the SMA/breakeven inputs. Runner trial before → after: 19.92%/1.33/
   −14.34% (2023-03-31→2026-11-10) → 21.98%/1.36/−14.34%
   (2023-10-31→2026-11-10). NOTE: the #6 investigation predicted
   standalone Catalyst would be unaffected — wrong: the stripped panel
   starts at CAOS inception, so the SMA is undefined for the first 7
   months on every path. MaxDD unchanged. SHORT HISTORY flagged
   (docstring, paper map, dashboard description).

## 13. Pseudocode

```
INPUT: daily closes for IWB, XLE, QQQ, SGOL, PDBC, DBMF, CAOS;
       monthly T5YIE breakeven be_m (CSV cache / fredgraph.csv), month-end tail(1), ffill'd
holdings = None; prev_key = None; xle_high = NaN; breaker_on = False
for each month-end T (chronological):
    gu = C_IWB(T) > mean(C_IWB over last 8 month-ends incl. T)   # strict
    lh = be_m(T) > 2.0                                          # strict
    rs = be_m(T) > be_m(T - 3 months)                           # strict
    if sma8(T) or be_m(T) or be_m(T - 3 months) undefined: emit zero weights; continue  # warmup; the booleans are never NaN
    target = REGIME_TABLE[(gu, lh, rs)]                          # §4 Step 3
    key = (gu, lh, rs)
    if target is outright XLE and holdings is not None:         # circuit breaker
        xle_high = C_XLE(T) if key != prev_key else max(xle_high, C_XLE(T))
        if not breaker_on and C_XLE(T)/xle_high - 1 <= -0.15: breaker_on = True
        elif breaker_on and C_XLE(T) >= 0.90*xle_high: breaker_on = False
    else: breaker_on = False
    if breaker_on: target = {CAOS: 1.0}
    if holdings is None: holdings = target
    else:
        holdings *= (1 + monthly_returns(T)); holdings /= sum(holdings)
        if key != prev_key or max|holdings - target| > 0.10: holdings = target
    emit holdings for T; prev_key = key                         # runner shifts to T+1
# daily: ffill monthly weights; hold constant between month-ends
# portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
