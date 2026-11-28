# Implementation Spec — Inflation Compass (Varadi 2026, growth × inflation 4-regime rotation)

**File:** `strategy_inflationcompass.py` (class `InflationCompass`)
**Source:** David Varadi (CSS Analytics), "The Inflation Compass Model"
(Jul 2026); BestFolio TAA Scoreboard Sep 2026 batch.
Saved: `docs/literature/web/inflationcompass-cssanalytics/paper-page.pdf`
(PDF snapshot, 2026-10-17); local PDF
`docs/literature/priority/cssanalytics-inflation-compass-2026.pdf`.
**Replication status:** verified replication (with the Oct-15 CPI-lookahead
audit fix, §3).
**Spec scope:** the `InflationCompass` class and its single registry mode.
`fetch_inflation_gauge` / `_slope_60d` are signal helpers; `main` is
validation-only.

## 1. Modes

| Mode | Description |
|---|---|
| `inflationcompass_standard` | The full 4-regime compass |

Only one mode. Parameters (from `INFLATIONCOMPASS_MODE_REGISTRY`):
`growth_sma_days = 200`, `level_threshold = 2.0` (%), `momentum_days = 60`;
`pos_basket`, `neg_basket`, `positions` as in §2.

Plus 1 labeled low-drawdown extension mode (Nov 25, 2026; audit §3) —
NEW mode only, original untouched:

| Mode | Proxy chain | Seam | Label |
|---|---|---|---|
| `inflationcompass_standard_ext` | IEF ← VFITX | 2002-07-30 | SPLICE (same 7-10y Treasury index) |

Same parameters as `inflationcompass_standard`. The `_ext` mode is NOT
auto-twinned with `_sahm` — it is added after the Sahm loop in the file.
Measured overlap cost VFITX vs IEF −0.30pp/yr (2002–2026, audit §3.2).
Earliest track start 1999-09-27 (runner-verified §10a).

## 2. Universe (exact tickers and roles)

Ticker roles (registry `"tickers"` — the mode's only declared role):
- `"growth"`: `SPY` (trend reference for the growth signal)

Further ticker sets are carried as basket mappings (NOT merged into
`"tickers"` — noted explicitly in the registry comment):

- `pos_basket` (inflation-positive basket): `XLE: 0.5, XLI: 1/6, XLF: 1/6, XLB: 1/6`
- `neg_basket` (inflation-negative basket): `XLU: 1/3, XLV: 1/3, XLP: 1/3`
- `positions` ((growth_up, inflation_on) → holdings):
  - `(True, True)`: `XLE: 1.0` (energy)
  - `(True, False)`: `XLK: 1.0` (technology)
  - `(False, True)`: `XLU: 1.0` (utilities)
  - `(False, False)`: `XLP: 0.5, IEF: 0.5` (staples + Treasuries)

Full investable set (code-computed `self.investable`, sorted):
`IEF, SPY, XLB, XLE, XLF, XLI, XLK, XLP, XLU, XLV`. B's columns (holdings only):
`IEF, XLK, XLE, XLP, XLU`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes for the investable set (Yahoo/`auto_adjust=True` in
  `main`; the runner supplies its price panel in library runs).
- **Inflation gauge** (`fetch_inflation_gauge` / `_get_gauge`):
  FRED `T5YIE` (5-year breakeven, daily) from **2003-01-01**; before that,
  trailing CPI YoY (`CPIAUCSL` monthly, `cpi/cpi.shift(12)*100−100`)
  forward-filled to daily. In offline mode: `data/fred_t5yie.csv` /
  `data/fred_cache.csv`.
  - **AUDIT FIX 2026-10-15 (lookahead):** `cpi_yoy.index += DateOffset(months=1, days=14)`
    so each CPI observation enters the gauge only after its BLS release
    (mid-following-month). Prior validation figures predate this fix.
- **Signal calendar:** signals evaluated on the **actual last trading day of
  each month** (`groupby(index.to_period("M")).tail(1)`); positions apply to
  the **next month** (no lookahead). Stored under Repo Convention A: `B[t]` =
  weights decided at close t; the runner applies the single execution shift
  `B.shift(1)` (the old internal extra shift was removed in the Oct 2026 fix).
- **Sector-ratio indicator:** daily sector returns → `pos`/`neg` basket
  returns → `indicator = cumprod(1+r_pos)/cumprod(1+r_neg)`.

## 4. Signal computation (per signal month-end T)

1. **Growth up:** `SPY close(T) > 200-day SMA(SPY)` (SMA = `.rolling(200).mean()`).
2. **Level:** `gauge(T) > 2.0` (%).
3. **Breakeven momentum:** `gauge(T) > gauge(T−60 trading days)`.
4. **Asset momentum:** OLS slope of a trailing-60-day regression on the
   sector-ratio indicator `> 0` (`_slope_60d`, demeaned x, raw=True apply).
5. **Inflation-ON** = Level AND (Breakeven momentum OR Asset momentum).

`sig` is `.dropna()`'d, so a month-end only emits if all four signals are
defined.

## 5. Portfolio construction (per signal month-end T)

Look up `(growth_up, inflation_on)` in `positions` (§2); assign exactly those
weights. The class raises `RuntimeError` if any month's weights do not sum to
1.0 within 1e-10 (hard error, not silent renormalize). `run_daily_direct`
re-checks the daily forward-filled weights the same way (active days only).

## 6. Comparison-edge summary (normative)

| Decision | Rule (as coded) |
|---|---|
| Growth comparison | strict `>` (SPY vs 200d SMA) |
| Level gate | strict `>` 2.0% |
| Momentum comparisons | strict `>` (gauge vs 60d-ago; slope > 0) |
| Inflation-ON | `level AND (be_mom OR asset_mom)` |
| Missing CPI pre-fix | n/a — the CPI shift fix (§3) removed the lookahead |

## 7. Warmup, validity, and start of track record

`compute_valid_start_date` = max of:
- the 200th valid observation of each needed price series
  (`s.index[growth_sma_days − 1]` for SPY and every basket/position ticker),
- the 60th valid gauge observation.

The class was constructed with `min_history_months=12`. `run()` calls
`strip_until_all_tickers_valid(S)` before `run_daily_direct`, so leading
all-NaN rows never reach the signal code.

**Panel contract (Oct 18, 2026):** the class does **not** override
`prepare_panel` and sets neither `PIT_MANAGED_UNIVERSE` nor `SELF_LOADING`,
so the runner applies the **default contract — trim to the common valid
period** (`panel.dropna(how="any")`). The strategy's own warmup
(200-day SMA + 60-day gauge history) is then computed on the trimmed panel;
early signals are suppressed by `compute_valid_start_date`, not by
reaching into pre-trim history.

## 8. Rebalance schedule and execution timing

- **Monthly.** Each month's regime is decided at its last trading day's close
  and takes effect for the **next month** (Convention A; no intra-month
  trading; weights forward-filled daily).
- **Costs:** none modeled.

## 9. Worked example

At month-end T: SPY close 5,900 > 200d SMA 5,700 (growth UP); gauge 2.4% >
2.0% (level ON); gauge 2.4% > 2.1% sixty trading days ago (breakeven momentum
ON) → inflation-ON regardless of the indicator slope. Regime (up, rising) →
**100% XLE** for month T+1.

## 10. Reference results (for validation, not for fitting)

- Map/docstring-recorded: **21.51% CAGR / 1.1043 Sharpe / −23.75% MaxDD
  (2003-05-14 → 2026-10-08)**; Sep 2026 ours −5.95% vs Scoreboard −4.00%;
  YTD 2026 ours 12.37% vs Scoreboard 18.10% — **partial** (Sep gap mostly
  signal-lag artifact).
- ⚠️ **STALE — re-run before quoting:** these figures **predate the
  Oct-15-2026 CPI-lookahead audit fix** (the `+1m14d` CPI shift), which the
  header flags explicitly. Do not quote 21.51%/1.1043/−23.75% as current
  until regenerated on the fixed code path.
- Paper-map row: `data/paper_algorithm_map.csv` (search
  `strategy_inflationcompass.py`).

### 10a. Extension modes (runner-trial verified Nov 25, 2026)

MaxDD is daily-basis unless stated; the monthly-basis figure follows in
parentheses. All figures total-return legs, window ends 2026-11-23.

- `inflationcompass_standard_ext`: **19.94% / 1.04 / −24.50% (−19.38%
  monthly)** (1999-09-27 → 2026-11-23). Proxy chain IEF←VFITX (SPLICE,
  seam 2002-07-30). KNOWN DISCREPANCY: overlap-window dCAGR +0.0588pp
  (orig 22.43% vs _ext 22.49%), 18 divergent days, first 2003-05-06 —
  the 200d SMA / gauge windows reach into the pre-seam VFITX leg, so the
  Apr 2003 regime call differs (original 50/50 XLP+IEF, _ext XLK); May
  2003 onward both hold XLK. See the file docstring for the mechanism.

## 11. Known deviations from the source

- **Pre-2003 gauge:** the card's trailing-CPI construction is used (per the
  card); documented, not our invention.
- **None otherwise** — the header states the rules are fully specified per
  Varadi's post.

## 12. Pseudocode

```
INPUT: daily closes for IEF, SPY, XLB, XLE, XLF, XLI, XLK, XLP, XLU, XLV
GAUGE = daily T5YIE from 2003-01-01 else CPI-YoY ffilled
        (each CPI obs shifted +1m14d so it enters only after BLS release)
IND = cumprod(1 + Σ w_pos*r) / cumprod(1 + Σ w_neg*r)   # sector-ratio level
for each month-end T (last trading day):
    g  = SPY(T) > SMA200(SPY)(T)
    lv = GAUGE(T) > 2.0
    bm = GAUGE(T) > GAUGE(T-60 trading days)
    am = OLS_slope_60d(IND)(T) > 0
    infl_on = lv and (bm or am)
    w = positions[(g, infl_on)]      # §2 table; sums to 1.0
    emit w as decision-month weights (Convention A: runner shifts for execution)
trim to compute_valid_start_date (200d SMA + 60d gauge); ffill daily
```
