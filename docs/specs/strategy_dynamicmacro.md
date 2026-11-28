# Implementation Spec — Dynamic Macro Allocation (BestFolio card reconstruction)

**File:** `strategy_dynamicmacro.py` (class `DynamicMacroAllocation`)
**Source:** Bill Sadek / BestFolio (2026), "Dynamic Macro Allocation"
(BestFolio card — rules NOT public);
https://bestfolio.app/strategies/dynamic-macro-allocation.
**Replication status:** LABELED RECONSTRUCTION. **DO NOT attribute to
Sadek.** The card's methodology section is not publicly accessible
(verified Oct 9, 2026: JS-gated page; no blog post, paper, or
third-party source documents the rule set). Everything below is a
best-effort reconstruction of a generic "dynamic macro allocation"
archetype. The only verified facts: it is a BestFolio adaptation by Bill
Sadek, it is tactical with an exit to cash/bonds when trends turn, and
the Sep 2026 scoreboard prints +3.3% month / +16.8% YTD / +23.4% 1Y.
**Spec scope:** the `DynamicMacroAllocation` implementation and its
single registry mode `dynamicmacro_reconstruction`.

## 1. Modes

| Mode | Regime inputs | Regime table |
|---|---|---|
| `dynamicmacro_reconstruction` | Growth: SPY > 200-day SMA; Inflation: gauge > 2.0% AND rising vs 60 trading days ago | 4 macro regimes → fixed allocations (all assumed) |

One mode only. Parameters: `growth_sma_days = 200`,
`level_threshold = 2.0` (percent), `momentum_days = 60`. The regime
allocation table is role-keyed and resolved to tickers in `__init__`.

Plus 1 labeled low-drawdown extension mode (Nov 25, 2026; audit §3) —
NEW mode only, original untouched:

| Mode | Proxy chain | Seam | Label |
|---|---|---|---|
| `dynamicmacro_reconstruction_ext` | DBC ← PCRIX | 2006-02-06 | PROXY (different index) |

Same parameters as `dynamicmacro_reconstruction`. The `_ext` mode is
NOT auto-twinned with `_sahm` — it is added after the Sahm loop in the
file. Measured overlap cost PCRIX vs DBC −0.53pp/yr (2006–2026, audit
§3.2; tracking error 10.3%/yr). Earliest track start 2005-08-24
(runner-verified §11a). The extension keeps the do-not-attribute label:
nothing is attributed to Sadek.

## 2. Universe (exact tickers and roles)

| Role | Ticker | Purpose |
|---|---|---|
| `growth` / `equity` | `SPY` | 200-day SMA growth signal; equity sleeve |
| `commodity` | `DBC` | Commodities sleeve |
| `gold` | `GLD` | Gold sleeve |
| `bond_long` | `TLT` | Long Treasury sleeve |
| `bond_short` | `SHY` | Short Treasury sleeve |

`DATA_SOURCES`: yahoo `["DBC", "GLD", "SHY", "SPY", "TLT"]`, fred
`["CPIAUCSL", "T5YIE"]`. There is no separate cash leg — the defensive
regimes use SHY/TLT.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes of the 5 ETFs from the runner's
  panel. `run(S)` applies `strip_until_all_tickers_valid(S)` first.
- **Inflation gauge** (same construction as Inflation Compass; §7):
  FRED T5YIE (daily) from 2003-01-01; CPI YoY (monthly, ffilled to daily)
  before 2003. Fetched via `_fred_series` — live via pandas_datareader,
  or from local caches (`data/fred_t5yie.csv`, `data/fred_cache.csv`) in
  offline/snapshot mode. In the runner path it is fetched on the fly
  over `[first price date − 400d, last price date]`.
- **Signal calendar:** monthly. The daily growth/inflation signal frame
  is reduced to month-ends (`groupby(index.to_period("M")).tail(1)` —
  the last observed trading-day row of each month).
- **No lookahead in the gauge:** T5YIE/CPI vintages are used as
  published; the 60-day momentum comparison and the month-end sampling
  use only data through the signal date.

## 4. Signal computation (per month-end T)

**Step 1 — growth state:** `g = 1` iff `SPY close_T > 200-day SMA_T`
(trailing, through T), else 0.

**Step 2 — inflation state:** `i = 1` iff `gauge_T > 2.0` AND
`gauge_T > gauge_{T−60 trading days}`, else 0.

**Step 3 — regime allocation** (ALL ASSUMED — the entire table is a
reconstruction):

| Regime (g, i) | Label | Allocation |
|---|---|---|
| (1, 1) | Reflation | 40% SPY / 30% DBC / 30% GLD |
| (1, 0) | Goldilocks | 60% SPY / 40% TLT |
| (0, 1) | Stagflation | 30% GLD / 30% DBC / 40% SHY |
| (0, 0) | Deflation scare | 60% TLT / 40% SHY |

**Step 4 — invariant guard:** every monthly row's weights are asserted
to sum to 1.0 (atol 1e-10); violation raises `RuntimeError` (fail
loudly).

## 5. Portfolio construction (per month-end T)

- The regime row is the full portfolio (no separate cash leg); monthly
  weights are forward-filled onto the daily index (union of monthly and
  daily indexes, `ffill`, then `reindex(px.index)`), held constant
  between month-ends.
- Daily rows are asserted to sum to 1.0 on active days (atol 1e-10);
  violation raises `RuntimeError`.
- Convention A: `B_d[t]` = weights decided at close t; the runner's
  `B.shift(1)` applies the one-day execution lag. Monthly signals are
  decided at the month-end close and held the next month.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Growth gate | Strict `SPY >` 200-day SMA (equality = growth off) |
| Inflation level | Strict `gauge >` 2.0 (equality = off) |
| Inflation momentum | Strict `gauge >` its 60-trading-day-ago value (equality = off) |
| Month-end sampling | Last observed trading-day row of the calendar month |

## 7. Inflation gauge construction

- `T5YIE`: FRED 5-year breakeven inflation rate, daily, used from
  2003-01-01 onward.
- `CPIAUCSL`: monthly CPI; YoY = `CPI / CPI.shift(12) × 100 − 100`,
  forward-filled to a business-day calendar, used before 2003-01-01.
- The gauge is the daily series stitched at 2003-01-01 (same
  construction as the Inflation Compass strategy). Lookahead note: FRED
  vintages are used as-published; CPI is inherently lagged by its
  release schedule — no vintage adjustment beyond the ffill.

## 8. Warmup, validity, and start of track record

- **Valid start date** (`compute_valid_start_date`): for each investable
  asset, the 200th daily observation (200-trading-day SMA warmup); plus
  the gauge's 61st valid observation (60-day momentum). The track record
  starts at the maximum of these — ≈ 200 trading days after the
  first-all-valid date (driven by DBC, starts 2006-02-03 → track record
  starts 2006-11-10).
- **Warmup is panel-relative (current code):** the 200-day SMA is
  computed on the panel AFTER `strip_until_all_tickers_valid` removes
  all pre-trim rows — the SPY history back to 1993 is destroyed by the
  strip.
- **Panel contract (Oct 18, 2026):** NON-DEFAULT — the strategy needs the
  **full untrimmed panel** so the 200-day SPY SMA warms up on real
  history. Per pretrim_analysis.md bucket (b): a 200-day rolling
  lookback is present AND extensive pre-trim history exists (SPY back to
  1993; trim driven by DBC 2006-02-03) — the default trim destroys the
  warmup and delays the first valid signal by up to 200 trading days.
  **Code follow-up pending:** no `prepare_panel` override exists, and
  `run()` re-trims internally via `strip_until_all_tickers_valid` — the
  signal computation must move to the untrimmed panel with the track
  record trimmed afterward at `compute_valid_start_date`. Do NOT change
  results until this lands.
- `min_history_months = 12` (base-class metadata).

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. The full portfolio rotates to the
  current regime's allocation at each month-end.
- **Signal → execution:** decided at the month-end close, held the next
  month (effective T+1 via the runner's shift). No lookahead.
- **Between signals:** target weights held constant (forward-filled)
  daily until the next month-end.
- **Costs:** none modeled.

## 10. Worked example

At the October 2022 month-end: SPY close $390, 200-day SMA $410 → 390 <
410 → growth OFF (g=0). Inflation gauge (T5YIE) 2.5% > 2.0 and above its
60-trading-day-ago value 2.2% → inflation ON (i=1). Regime (0,1) =
stagflation → November 2022 held 30% GLD / 30% DBC / 40% SHY, effective
from the first trading day of November.

## 11. Reference results (for validation, not for fitting)

From the Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `dynamicmacro_reconstruction`: **8.34% CAGR / 0.82 Sharpe / −19.17%
  MaxDD** (2006-11-10 → 2026-10-16).

**DO NOT attribute these numbers to Sadek** — they are the
reconstruction's, not his. For scale: the file's docstring reports the
reconstruction printed −2.37% Sep 2026 / −1.73% YTD vs the scoreboard's
+3.3% / +16.8% — the gap is expected (rules not public) and is itself
evidence against treating this as Sadek's strategy.

### 11a. Extension modes (runner-trial verified Nov 25, 2026)

MaxDD is daily-basis unless stated; the monthly-basis figure follows in
parentheses. All figures total-return legs, window ends 2026-11-23.

- `dynamicmacro_reconstruction_ext`: **8.55% / 0.84 / −20.80% (−16.87%
  monthly)** (2005-08-24 → 2026-11-23). Proxy chain DBC←PCRIX (PROXY,
  seam 2006-02-06). KNOWN DISCREPANCY: overlap-window dCAGR +0.0250pp
  (orig 7.73% vs _ext 7.76%), 13 divergent days, first 2006-11-13 — the
  200d SMA / 60d gauge windows reach into the pre-seam PCRIX leg, so the
  Sep–Oct 2006 regime calls differ (original (False,False) 60% TLT/40%
  SHY, _ext (True,False) 60% SPY/40% TLT); Nov 2006 onward both 60%
  SPY/40% TLT. See the file docstring for the mechanism. **DO NOT
  attribute these numbers to Sadek.**

## 12. Known deviations from the source

1. **The entire rule set is assumed** (reconstruction): regime inputs,
   thresholds, and the 4-regime allocation table are generic
   macro-regime archetype choices, not Sadek's rules.
2. **Inflation gauge** (T5YIE/CPI stitch) is borrowed from the Inflation
   Compass construction — documented, not from the card.
3. **Execution timing:** month-end signals applied to the next month
   (library-wide no-lookahead convention).

## 13. Pseudocode

```
INPUT: daily panel S (SPY, TLT, GLD, DBC, SHY); FRED T5YIE + CPIAUCSL
S = strip_until_all_tickers_valid(S)              # current code; see §8
gauge = stitch(T5YIE from 2003, CPI-YoY-ffilled before 2003) on daily idx
growth_up = SPY > SPY.rolling(200).mean()
infl_on   = (gauge > 2.0) & (gauge > gauge.shift(60))
sig = month-end rows of {growth_up, infl_on}
for each month-end T:
    B[T] = regime_table[(growth_up[T], infl_on[T])]   # §4 table; assert Σ=1
start = max(200th obs per asset, 61st gauge obs)      # compute_valid_start_date
B_d = B ffill-reindexed onto S.index from start       # Convention A
# each month-end's regime allocation takes effect the next trading day
```
