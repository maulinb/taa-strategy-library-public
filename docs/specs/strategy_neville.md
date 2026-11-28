# Implementation Spec — Inflation-Regime Allocation (Neville et al. 2021)

**File:** `strategy_neville.py` (class `NevilleInflation`)
**Source:** Neville, Draaisma, Funnell, Harvey & Van Hemert (2021), "The Best Strategies for
Inflationary Times," Journal of Portfolio Management (Man Group / SSRN 3813202).
Paper regime rules (exact): an inflation episode BEGINS when YoY CPI rises to 5% or higher;
ENDS when YoY CPI falls below 50% of its trailing 24-month peak; 8 US episodes 1926–2020.
**Replication status:** labeled reconstruction (ETF implementation of the paper's regime rules).
**Spec scope:** all four registry modes (`neville_trend`, `neville_commodities`,
`neville_energies`, `neville_defensive`).

## 1. Modes

All modes hold **60/40 SPY/AGG outside inflation regimes** and rotate into a sleeve inside them:

| Mode | `sleeve` | In-regime allocation |
|---|---|---|
| `neville_trend` | `trend` | 12m time-series momentum sleeve over SPY/EFA/AGG/DBC/GLD: equal-weight the positive-momentum assets; if none positive → 100% BIL |
| `neville_commodities` | `commodities` | 50% DBC / 50% GLD |
| `neville_commodities_ext` | `commodities` | 50% DBC / 50% GLD — trim-only: BIL never held, TBILL only unbinds the panel trim (§13) |
| `neville_energies` | `energies` | 100% XLE |
| `neville_defensive` | `defensive` | 1/3 DBC + 1/3 GLD + 1/3 trend sleeve |

The paper's Exhibit 2 motivation: trend-following +25% in inflation regimes (+15% otherwise),
commodities-energies +41%, industrial metals +19%; stocks and bonds perform poorly (60/40 suffers).

## 2. Universe (exact tickers and roles)

Per-algorithm ticker roles (`_TICKERS`, read from config; logic uses roles, never literals):

| Role | Ticker |
|---|---|
| `equity` | `SPY` (60/40 baseline + trend universe member) |
| `developed` | `EFA` (trend universe member) |
| `bond` | `AGG` (60/40 baseline + trend universe member) |
| `commodity` | `DBC` (broad commodity sleeve) |
| `gold` | `GLD` (gold sleeve) |
| `energy` | `XLE` (energy sleeve) |
| `cash` | `BIL` (T-bill cash; trend-sleeve fallback) |

Column universe `ALL_COLS = [SPY, EFA, AGG, DBC, GLD, XLE, BIL]`; trend universe
`TREND_UNIVERSE = [SPY, EFA, AGG, DBC, GLD]`. Mode-specific required tickers
(`REQUIRED_BY_SLEEVE`): trend/defensive need SPY,EFA,AGG,DBC,GLD,BIL; commodities needs
SPY,AGG,DBC,GLD; energies needs SPY,AGG,XLE.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes from the runner's Yahoo panel
  (`DATA_SOURCES["yahoo"] = AGG, BIL, DBC, EFA, GLD, SPY, XLE`), resampled to month-end
  closes inside `weights()`.
- **CPI:** FRED `CPIAUCSL` (monthly, SA) via `data_loader.load_fred_with_fallback`
  from 1947-01-01, resampled to month-end, forward-filled.
- **Reporting lag (A1):** CPI for month M is released mid-month M+1, so at a month-end
  decision only CPI through T−1 is known. The causal regime series is shifted a further
  month: `regime_alloc[M] = causal_regime[M−2]` (**2-month lag**, `REGIME_LAG_MONTHS = 2`).
  Strictly no lookahead. Revised CPI vintage used (A2; YoY revisions immaterial).
- Unknown-regime months (first 2 months, insufficient CPI history) default to 60/40 (A6).

## 4. Signal computation

**Regime state** (`inflation_regime_monthly`, causal loop over monthly CPI):

```
yoy = CPI / CPI.shift(12) × 100 − 100
in_ep = False
for each month i:
    if yoy[i] is NaN: state[i] = in_ep (carry)
    elif not in_ep and yoy[i] >= 5.0:        in_ep = True    # REGIME_START_YOY
    elif in_ep and yoy[i] < 0.5 × max(yoy[i−23..i]): in_ep = False  # REGIME_END_FRAC
    state[i] = in_ep
```

The state is then lagged 2 months for allocation.

**Trend sleeve** (`_trend_weights_monthly`, Faber-style 12m TSMOM, A3):

```
mom12 = P / P.shift(12) − 1   (TREND_LOOKBACK = 12 months, on month-end closes)
positives = assets with mom12 > 0  (strict)
w = equal-weight over positives; if none positive and BIL available → 100% BIL
```

## 5. Portfolio construction (per month-end T)

```
if in_inflation[T] == 1:
    trend:       w = trend sleeve weights
    commodities: w[DBC] = 0.5, w[GLD] = 0.5
    energies:    w[XLE] = 1.0
    defensive:   w[DBC] = w[GLD] = 1/3; w += (1/3) × trend sleeve weights
else:
    w[SPY] = 0.6, w[AGG] = 0.4
```

Guards: any row summing to ~0 falls back to 60/40 SPY/AGG; **no weights are emitted
before every required ticker (per sleeve) has valid prices** — rows before the max
first-valid date of the required tickers are zeroed.

**Weight invariant:** all emitted rows sum to 1.0 (defensive: 1/3+1/3+1/3×1 = 1.0).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Episode start | `yoy >= 5.0` (inclusive) |
| Episode end | `yoy < 0.5 × trailing-24m peak` (strict; window = months i−23..i inclusive) |
| NaN YoY | carry current episode state |
| Trend positives | strict `mom12 > 0`; exactly 0.0 excluded |
| Trend fallback | 100% BIL iff NO positive-momentum asset (and BIL in panel) |

## 7. Warmup, validity, and start of track record

- No `min_history_months` set (base default 0).
- Effective warmup: the per-sleeve required tickers' first-valid dates (DBC ~2006,
  GLD 2004, TIP-era constraints don't apply here). The regime detector runs on CPI
  from 1947, so the regime series is warm from the start; the binding constraint is
  price history for the sleeve tickers (and 12m momentum needs 12 months).
- **Panel contract (Oct 18, 2026):** does NOT override `Algo.prepare_panel` — relies
  on the runner's default panel. The class exposes `weights(X)` (not `run_daily_direct`);
  the runner drives it on its standard (default-trimmed) frame. The 12m momentum and
  CPI lookbacks are satisfied within the standard frame; no pre-trim history is required.
  FRED CPI is loaded independently via `data_loader`.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly (A5). Signals computed at month-end apply to the
  following month.
- **Signal → execution:** month-end weights forward-filled onto the daily index
  (`reindex(X.index, method="ffill")`); the runner applies `B.shift(1)` (T+1). No lookahead.
- **Between signals:** weights held constant (forward-filled).

## 9. Reference results (for validation, not for fitting)

Not recorded in the docstring as strategy-level CAGR/Sharpe/MaxDD — re-run before
quoting. The docstring records only episode-level validation facts:

- **2021–22 inflation episode proved the thesis:** energies sleeve **+38.9%** vs
  **−0.1%** for 60/40 (per docstring SOURCE/validation note).
- `main()` prints per-episode sleeve returns (annualized, lagged allocation window)
  and in-regime vs out-of-regime monthly returns for DBC, GLD, XLE, and 60/40 SPY/AGG.
- Note: only ~2 full inflation episodes exist in the ETF window (small-sample honesty
  is flagged in `main()`).

## 10. Known deviations from the paper (A1–A6)

- **A1:** 2-month reporting lag on CPI (release timing).
- **A2:** revised CPI vintage, not real-time vintages (immaterial).
- **A3:** trend sleeve = 12m Faber-style TSMOM; the paper's own trend system is a
  multi-lookback futures program not replicable with ETFs.
- **A4:** "Commodities" = DBC + GLD; "Energies" = XLE (the paper's +41% is a
  commodity-subindex result).
- **A5:** monthly rebalancing; signals at month-end apply to the following month.
- **A6:** unknown-regime months default to 60/40.

## 11. Ambiguity flags (code is normative; say so)

1. **Docstring section mismatch (stale template text):** the `ALGORITHM INTUITION`,
   `WHEN IT WORKS / WHEN IT DOESN'T` sections describe *sector rotation*
   (defensives/cyclicals/tech leadership, sector dispersion) — but this strategy
   implements *inflation-regime allocation*, not sector rotation. The `WHEN IT
   DOESN'T` text about "sector value 2003–2026" and the DRAWDOWN ANATOMY's "2022: all
   sectors fell together" are likewise sector-rotation boilerplate that does not
   describe the implemented modes. Follow the CODE; those docstring sections should be
   marked "needs review" (the file's own maintenance note agrees: mark over wrong).
2. **`weights()` vs `run()`:** the class implements `weights(X)`, not the
   `run_daily_direct` path used by most strategies — a builder wiring it into the
   standard runner must confirm which entry point the runner calls for this class.
3. **`REQUIRED_BY_SLEEVE` uses literal tickers** (SPY/EFA/…) while the class docstring
   claims "logic reads tickers ONLY via config" — the sleeve lists are literal
   module constants, the role mapping is config-driven. Behaviorally equivalent today
   (same tickers), but a ticker change must update BOTH `_TICKERS` and the constants.

## 12. Pseudocode

```
INPUT: daily closes P for [SPY,EFA,AGG,DBC,GLD,XLE,BIL]; monthly CPIAUCSL from 1947
yoy = CPI/CPI.shift(12)×100 − 100
state = causal episode loop: start at yoy≥5; end at yoy<0.5×trailing-24m-peak; NaN carries
alloc_state[M] = state[M−2]                                  # 2-month reporting lag
px_m = month-end closes
mom12 = px_m / px_m.shift(12) − 1
for each month-end T:
    if alloc_state[T] == 1:
        trend:       w = EW over {mom12>0 in [SPY,EFA,AGG,DBC,GLD]}, else 100% BIL
        commodities: w = 50% DBC / 50% GLD
        energies:    w = 100% XLE
        defensive:   w = 1/3 DBC + 1/3 GLD + 1/3 × trend
    else: w = 60% SPY / 40% AGG
    if row empty → 60/40; zero rows before all required tickers valid
    emit w for T                          # forward-filled daily; effective T+1 via runner shift
```

## 13. Low-drawdown `_ext` mode (Nov 25, 2026, batch D1) — TRIM-ONLY

`neville_commodities` never holds BIL: in-inflation it is 50% DBC /
50% GLD, out-of-inflation 60% SPY / 40% AGG, and the trend-sleeve
cash fallback is unused by this sleeve (`REQUIRED_BY_SLEEVE
["commodities"]` omits cash). The `_ext` therefore carries NO cash
swap and builds NO DTB3 series. Its only change is the registry
entry's `"cash": "TBILL"`, which unbinds BIL from the panel trim so
the mode's window extends to DBC inception. Carries the original's
0.5 stress throttle.

| Mode | Cash role | Full window (total-return leg) | Overlap window 2007-05-31→2026-11-23 |
|---|---|---|---|
| `neville_commodities_ext` | TBILL (panel-scope only; never held) | 8.01% / 0.85 / −28.52% / −25.57%, 2006-02-28→2026-11-23 | 7.90% / −28.52% / −25.57% vs original 7.90% / −28.52% / −25.57% (+0.00pp) |

Figures are CAGR / Sharpe / MaxDD-daily / MaxDD-monthly from the
FILE_FILTER trial grading output (55 ran, 0 omitted). The overlap
reproduces the original exactly — as expected for a trim-only mode.

**Honest start (corrected from the build list):** 2006-02-28, not
2004-11-30. DBC is a required and held sleeve leg (first valid
2006-02-06); the audit §10 row assumed GLD binds. The panel-scope
line confirms the panel starts 2006-02-06 with 6 tickers.
