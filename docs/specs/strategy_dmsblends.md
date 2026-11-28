# Implementation Spec — DMS Blended Portfolios (PermPort / Quiet Compounding / Lowkey)

**File:** `strategy_dmsblends.py` (classes `DMSPermanentPortfolio`,
`DMSQuietCompounding`, `DMSLowkey`, shared `_DMSBlendBase`)
**Source:** Dual Momentum Systems (2026): "DMS Permanent Portfolio"
(https://dualmomentumsystems.com/strategies/permanent-portfolio-dms),
"Quiet Compounding"
(https://dualmomentumsystems.com/strategies/quiet-compounding),
"Lowkey" (https://dualmomentumsystems.com/strategies/lowkey).
Local snapshot: `docs/literature/web/dmsblends-dualmomentum/paper-page.pdf`.
**Replication status:** verified replication.
**Spec scope:** all three blend modes in the file. `permpor_dms` is a
standalone static allocation with drift bands; `quietcompounding` and
`lowkey` are fund-of-funds that run component algos internally
(Carrier, Catalyst, GPMv, Triad) as synthetic assets. Component algos
are specified in their own files; this spec covers how the blends
consume them.

## 1. Modes

`DMSBLEND_MODE_REGISTRY` holds 3 modes, constructed via the
`DMSBlend_from_registry` factory. Modes are NEVER collapsed — one
parameter table per mode:

| Parameter | `permpor_dms` | `quietcompounding` | `lowkey` |
|---|---|---|---|
| Label | DMS Permanent Portfolio (modernized Browne) | DMS Quiet Compounding | DMS Lowkey |
| Structure | static 5-asset allocation | 25% each of 4 component strategies | 60% Carrier / 40% PermPort DMS |
| Targets | CLSE 12.5%, HFGM 12.5%, SGOL 25%, DBMF 25%, CAOS 25% | Carrier 25%, Catalyst 25%, GPMv 25%, Triad 25% | Carrier 60%, PermPortDMS 40% |
| Rebalance trigger | every January + any quadrant <15% or >35% | every January (December month-end reset) | every January (December month-end reset) |
| Drift behavior | drift between resets | drift between resets | drift between resets |
| Citation | Dual Momentum Systems; CLSE 12.5%/HFGM 12.5%/SGOL 25%/DBMF 25%/CAOS 25%; annual + 15/35 drift bands | Dual Momentum Systems; 25% each base unleveraged; annual January rebalance | Dual Momentum Systems; 60/40; annual January rebalance |

Component mapping (exact constructors used):
- `quietcompounding`: `DMSCarrier.from_registry("carrier_base")`,
  `DMSCatalyst.from_registry("catalyst_base")`,
  `GeneralizedProtectiveMomentumVariant()` (from
  `strategy_gpmv.py`), `DMSTriadPlusPlus.from_registry("triad")` —
  all base/unleveraged variants.
- `lowkey`: `DMSCarrier.from_registry("carrier_base")`,
  `DMSPermanentPortfolio()`.

## 2. Universe (exact tickers and roles)

**`permpor_dms` (5 tickers):**
| Quadrant | Ticker(s) | Target |
|---|---|---|
| Prosperity | CLSE 12.5% + HFGM 12.5% | 25% |
| Inflation | SGOL | 25% |
| Recession | DBMF | 25% |
| Crisis | CAOS | 25% |

**`quietcompounding` / `lowkey`:** the top-level universe is not tickers
but **synthetic component assets** ("Carrier", "Catalyst", "GPMv",
"Triad" / "Carrier", "PermPortDMS"). The underlying price tickers are
the union of the components' tickers (IWB, QQQ, DBMF, CLSE, IEF, XLE,
SGOL, PDBC, CAOS, VXUS, IWS, EDV, plus GPMv's set — see
`strategy_gpmv.py`). The blend subsets the runner panel to its own
tickers BEFORE stripping, so an unrelated ticker (e.g. HFGM, which QC
doesn't use) cannot truncate the window.

`DATA_SOURCES` Yahoo list (29 names) is the discovery superset;
missing tickers fail loudly.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (split- and dividend-adjusted).
- **No external series:** no FRED, no CSV macro inputs for the blends
  themselves (components bring their own: Carrier's HY-spread CSV,
  Catalyst's T5YIE CSV — see their specs).
- **Point-in-time:** the blends compute no signals of their own;
  timing risk lives inside the components. The blend-level operations
  (drift simulation, January reset) use only month-end closes ≤ T.

## 4. Signal computation (per signal month-end T)

The blends have **no signal** — only allocation mechanics.

**`permpor_dms` — drift-and-band holdings:**
1. Month-end closes; monthly returns `mret`.
2. `holdings` starts at TARGET on the first valid month.
3. Each subsequent month: `holdings *= (1 + mret)`; renormalize to sum
   1 (if the sum is ≤ 0, reset to TARGET).
4. **Rebalance trigger:** if `T.month == 1` (January) OR any
   quadrant's weight < 15% or > 35% → `holdings = TARGET`.
   Quadrants: prosperity = CLSE+HFGM, inflation = SGOL, recession =
   DBMF, crisis = CAOS. (DMS notes the bands never fired in their
   history — A3.)

**`quietcompounding` / `lowkey` — `_blend`:**
1. **Component daily returns:** each component algo is run on the
   shared price frame via `_run_component_daily_returns`:
   `r = (res.B.shift(1) * (res.X − 1)).sum(axis=1)` — the one-day
   execution lag is applied INSIDE (Convention A; omitting it would
   give component legs 1-day lookahead — fixed 2026-10-12). Leading
   pre-active (flat) periods are trimmed per component.
2. **Synthetic prices:** `comp_px = (1 + comp_rets).cumprod()` on the
   intersection of component return dates (`.dropna()`).
3. **Top-level monthly weights on synthetic prices:** month-end
   synthetic closes; `holdings` starts at the target mix on the first
   month; each month drift by synthetic monthly returns and
   renormalize; **reset to target at every December month-end** so
   January starts at target (the December Bm row forward-fills through
   January).
4. The top-level `AlgoResult` is built on the synthetic price frame —
   the blend's "assets" are the component equity curves.

## 5. Portfolio construction (per signal month-end T)

- **`permpor_dms`:** the drifted `holdings` vector over the 5 tickers
  (sums to 1.0 by construction; reset to TARGET on January/band
  triggers).
- **`quietcompounding`:** 25/25/25/25 over the four synthetic
  components at each reset; drifting between.
- **`lowkey`:** 60/40 Carrier/PermPortDMS at each reset; drifting
  between.
- **No leverage, no cash sleeve:** allocations always sum to 1.0 across
  the blend's assets. (Components may individually hold cash/bonds —
  Carrier's IEF, Catalyst's CAOS — but the blend layer adds none.)
- **Weight invariant:** blend rows sum to 1.0 (drift simulation
  renormalizes every month).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| PermPort quadrant bands | Strict `< 0.15` / `> 0.35`; exactly 15%/35% does NOT trigger |
| January reset | `T.month == 1` (permpor) / `T.month == 12` (blends reset at December month-end) |
| Zero/negative drift sum | Reset to target (defensive; cannot produce NaN weights) |
| Component return intersection | `.dropna()` — the blend window is the intersection of component active windows (A2) |
| Component tie-breaking | Per each component's own spec |

## 7. Fund-of-funds mechanics (strategy-specific)

The two true blends are implemented as a fund-of-funds: components are
instantiated as algo objects, run on the shared price frame, and their
daily return streams become synthetic tradable assets. Two subtleties
builders must reproduce exactly:

1. **Execution-lag placement:** the shift(1) is applied to each
   component's B INSIDE `_run_component_daily_returns`, before the
   synthetic prices are built — so the synthetic price legs already
   carry the 1-day execution lag, and the top-level `_blend` returns
   Convention-A weights (runner shifts once more). Double-shifting or
   zero-shifting either layer introduces ±1 day of lookahead/lag.
2. **December reset:** the top-level reset fires on the December
   month-end row (not January), because the monthly weights are
   forward-filled — the December target row is what January holds.

## 8. Warmup, validity, and start of track record

- **`permpor_dms`:** no indicator warmup — holdings start at TARGET on
  the first month all 5 tickers are valid. Binding ticker: **HFGM**
  (inception 2025); reference track record starts **2025-04-30**.
- **`quietcompounding`:** the track record starts at the intersection
  of component active windows — **2023-10-31** in the reference run
  (component warmups, esp. Catalyst's 8-month SMA and the CLSE/CAOS
  inception constraints, per A2). Fixed 2026-11-14 (#6): was
  **2025-11-28** before the `_DMSBlendBase.prepare_panel` override —
  the default trim started the panel at HFGM inception (2025-04-15)
  and Triad's 8-month warmup then bound the start.
- **`lowkey`:** **2025-04-30** (Carrier + PermPortDMS windows).
- The blend `run()` subsets to its own tickers before
  `strip_until_all_tickers_valid` (an unrelated ticker can't truncate
  the window), then computes.
- **Caveat (embedded components):** components run on the blend's
  trimmed frame, not on full history. In particular the embedded
  `DMSTriadPlusPlus` (mode `triad`) declares a full-panel contract in
  its own spec (§8 of `strategy_dmstriadplusplus.md`) for its IWB
  running-high state machine — inside `quietcompounding` that contract
  cannot be honored (the blend hands it a frame starting at the blend's
  own trim). This is a known limitation of the fund-of-funds
  construction, not a blend-level contract change.
- **Panel contract (Oct 18, 2026; OVERRIDDEN Nov 14, 2026, #6):**
  `_DMSBlendBase.prepare_panel` returns the panel UNTRIMMED for all
  three modes. The default trim (drop any row where ANY ticker is
  NaN) fired on the module's 28-ticker panel — including HFGM, which
  quietcompounding never holds — and started the panel at HFGM
  inception (2025-04-15), destroying the warmup history the
  components' rolling indicators need (Triad 8m trend, Catalyst 8m
  SMA, GPMv 12m momentum) and truncating quietcompounding's runner
  window to 2025-11-28. The blend subsets to its own tickers and
  strips per blend in `run()`, and each component enforces its own
  warmup, so no trim is needed at the blend layer. lowkey /
  permpor_dms are unaffected (their own strip already lands on HFGM
  2025-04-15).

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** annual (+ drift bands for permpor_dms).
  Between resets, block weights drift with relative performance —
  winners are allowed to run within the year.
- **Signal → execution (Convention A):** blend-level monthly weights
  are Convention-A (recorded at T, runner shifts to T+1). Component
  legs already include their own 1-day lag (§7.1) — the runner's single
  shift applies only to the blend layer.
- **Daily returns accounting:** top-level Σ over synthetic components
  of w(d−1) × (synthetic_P(d)/synthetic_P(d−1)); equivalently the
  component-return stream re-weighted monthly.

## 10. Worked example

`permpor_dms`: targets CLSE 12.5 / HFGM 12.5 / SGOL 25 / DBMF 25 /
CAOS 25. Suppose a year-end month has drifted holdings CLSE 14%,
HFGM 11%, SGOL 28%, DBMF 24%, CAOS 23%: quadrants = prosperity 25%,
inflation 28%, recession 24%, crisis 23% — all within 15–35%, and it
is not January → no reset; holdings keep drifting. At the next
January month-end → reset to exactly 12.5/12.5/25/25/25.

`quietcompounding`: at a December month-end the synthetic-component
holdings have drifted to Carrier 31%, Catalyst 22%, GPMv 26%, Triad
21% → reset to 25/25/25/25; January holds the reset mix; February's
row = January-reset mix drifted by January synthetic returns.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `permpor_dms`: **19.25% CAGR / 1.79 Sharpe / −7.08% MaxDD**
  (2025-04-30 → 2026-10-16).
- `quietcompounding`: **19.82% CAGR / 1.86 Sharpe / −9.28% MaxDD**
  (2023-10-31 → 2026-11-10) — runner trial on branch
  fix/dmsblends-qc-trim, frozen Nov 10, 2026 snapshot. Was 19.86% /
  2.29 / −6.03% (2025-11-28 → 2026-10-16) before the Nov 14, 2026
  #6 panel-trim fix; the old window was truncated by the trim.
- `lowkey`: **24.50% CAGR / 2.46 Sharpe / −6.59% MaxDD**
  (2025-04-30 → 2026-10-16).

DMS published (proxy histories, much longer windows): PermPort 10.0%
/ −10.9% / MAR 0.92 (Jan 1980 → Oct 2026); QuietCompounding 15.6% /
−7.2% / UPI 6.33 (May 2003 → Oct 2026); Lowkey 12.0% / −10.0% / UPI
3.60 (Jan 1997 → Oct 2026). The file header's validation figures
(20.96%/1.90/−7.08% for permpor_dms; 22.46%/2.11/−9.14% and
26.42%/2.61/−6.59% for QC/lowkey) predate the Oct 12–13 timing fixes
— use the Oct 17 library figures above. All windows are short; treat
as provisional, not as source validation. SHORT HISTORY: per-mode
Sharpe SEs — permpor_dms ~1.40, lowkey ~1.67, quietcompounding ~0.95
— all 95% CIs include zero (flagged Nov 14, 2026, #6).

## 12. Known deviations from the paper / write-up

1. **A1:** blends run component algos internally; each component is a
   synthetic asset in the top-level `AlgoResult`; top-level weights
   reset each January and drift between (per DMS).
2. **A2:** blend window = intersection of component active windows
   (Carrier/Catalyst constrained by CLSE/CAOS inception).
3. **A3:** PermPort 15%/35% drift bands implemented; DMS notes they
   never fired in their history.
4. **A4:** real-ETF windows only; DMS's longer histories use proxies.
5. **Execution timing:** the 2026-10-12 fix standardized both layers
   to Convention A (t+1); earlier figures mixed conventions.
6. **Embedded-component caveat:** see §8 — the embedded Triad's
   full-panel contract is not honored inside `quietcompounding`.
7. **Nov 14, 2026 (#6) panel-trim fix + SHORT-HISTORY flag:** see §8.
   `prepare_panel` override in `_DMSBlendBase`; Catalyst warmup-guard
   fix in `strategy_dmscatalyst.py`. Runner trial before → after:
   quietcompounding 11.67%/1.21/−7.17% (2025-11-28→2026-11-10) →
   19.82%/1.86/−9.28% (2023-10-31→2026-11-10); lowkey and
   permpor_dms unchanged. All three modes flagged SHORT HISTORY
   (docstring, paper map, dashboard description).

## 13. Pseudocode

```
# ---- permpor_dms ----
INPUT: daily closes for CLSE, HFGM, SGOL, DBMF, CAOS
TARGET = {CLSE:.125, HFGM:.125, SGOL:.25, DBMF:.25, CAOS:.25}
QUADS = {prosperity:[CLSE,HFGM], inflation:[SGOL], recession:[DBMF], crisis:[CAOS]}
holdings = None
for each month-end T (chronological):
    if holdings is None: holdings = TARGET
    else:
        holdings *= (1 + monthly_returns(T)); holdings /= sum(holdings)
        qw = {q: sum(holdings[t] for t in tickers)}
        if T.month == 1 or min(qw) < 0.15 or max(qw) > 0.35: holdings = TARGET
    emit holdings for T                                     # runner shifts to T+1

# ---- quietcompounding / lowkey ----
INPUT: daily closes for the union of component tickers
for each component C: r_C = (C.B.shift(1) * (C.X - 1)).sum(axis=1)   # lag INSIDE
    trim C's leading flat period
comp_rets = DataFrame({C: r_C}).dropna()                    # intersection window
synth_px = (1 + comp_rets).cumprod()
holdings = None
for each month-end T of synth_px (chronological):
    if holdings is None or T.month == 12: holdings = target_mix   # Dec reset
    else: holdings *= (1 + synth_monthly_returns(T)); holdings /= sum(holdings)
    emit holdings for T                                     # runner shifts to T+1
# target_mix: QC = 25/25/25/25; LK = 60/40 Carrier/PermPortDMS
```
