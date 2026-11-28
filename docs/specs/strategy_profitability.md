# Implementation Spec — Profitability Retrospective (Novy-Marx & Medhat 2025)

**File:** `strategy_profitability.py` (class `ProfitabilityScreen`)
**Source:** Novy-Marx, R. & Medhat, M. (2025), "Profitability
Retrospective", NBER Working Paper 33601. https://www.nber.org/papers/w33601
**Replication status:** FAITHFUL RECONSTRUCTION of the paper's core finding
((Gross Profit + R&D)/Total Assets dominates plain Gross Profit/Assets),
**with the measurement caveat in §4** — the code implements the sort on
**net income**, not operating income (see Ambiguity flags).
**Spec scope:** all 3 modes in `PROFIT_MODE_REGISTRY` (= `MODE_REGISTRY`).
`PIT_MANAGED_UNIVERSE = True` — manages its own point-in-time universe and
is exempt from the runner's panel trim; it self-loads its price panel.

## 1. Modes

| Mode | `measure` | `long_short` | Rule |
|---|---|---|---|
| `opinc_assets` | `oi` | False | Top quintile by profitability score, equal weight (baseline) |
| `oird_assets` | `oird` | False | Top quintile by (profit + R&D)/Assets, equal weight (paper's preferred measure) |
| `oird_ls` | `oird` | True | Long top quintile / short bottom quintile on the R&D-adjusted measure |

Registry tickers for every mode: `{"cash": "SHY"}`.

## 2. Universe (exact tickers and roles)

**Dynamic candidate universe:** point-in-time S&P 500 members from
`data.investable_universe.members_on("sp500", rdate)` at each June
rebalance, intersected with symbols present in the PIT fundamentals cache
and the price panel. `self.investable` documents the full candidate panel
(`_panel_tickers()` from `sp500_ohlcv.parquet` + the cash leg) for ticker
discovery.

**Named ticker role:** `{"cash": "SHY"}` — the only declared Yahoo/FMP
name reaching the runner's price loader (DATA_SOURCES yahoo: ["SHY"]).
SHY is the cash leg for the long-short mode (longs +0.5 / shorts −0.5 /
cash 1.0 → net 1.0); long-only modes hold no cash.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes self-loaded from `data/sp500_ohlcv.parquet`
  (`_load_panel()`, memoized) — the full ~909-ticker PIT candidate panel.
  Post-PR-#53 (declare-then-use) the runner filters its panel to the
  declared names (SHY only), so `run()` loads the candidate panel itself
  and joins the SHY cash leg from the runner panel (raises `RuntimeError`
  if SHY is missing).
- **Fundamentals:** `data/fundamentals_pit_annual.csv` (PIT annual cache).
  `_load_fund()` pivots per (symbol, fiscal year): income-statement rows
  (`netIncome`, `researchAndDevelopmentExpenses` — R&D NaN → 0.0,
  `drop_duplicates` keep last per symbol/fyear) inner-joined with
  balance-sheet rows (`totalAssets`).
- **PIT timing:** at each June rebalance date, membership is
  `members_on("sp500", rdate)` and the fundamentals vintage is fiscal year
  `rdate.year − 1` (Fama-French June timing — prior fiscal year's
  statements, publicly available by June).

## 4. Signal computation — !!! MEASUREMENT FLAG (follow the CODE)

Per June rebalance date `rdate`, fiscal year `fyear = rdate.year − 1`:

1. `members` = PIT S&P 500 members on `rdate`.
2. Screen the fundamentals: `fyear` match, symbol in members,
   `netIncome`/`totalAssets` non-null, `totalAssets > 0`. Fewer than 20
   rows → no picks that year.
3. **Score (CODE):**
   - `oird` modes: `score = (netIncome + researchAndDevelopmentExpenses) / totalAssets`
   - `oi` mode: `score = netIncome / totalAssets`
   
   **The code uses NET INCOME, not operating income and not gross profit**
   (the annual cache lacks `operatingIncome`; `_load_fund` documents:
   "Net income is after ALL expenses incl. R&D, so the add-back is valid.
   (GP+R&D) would double-count since R&D sits below the GP line."). The
   net-income proxy is disclosed in the docstring (SOURCE deviation 5)
   and, since Nov 2026, in the registry labels themselves, which name
   the computed NI measures — see Ambiguity flags.
4. Sanity filter: keep `score ∈ [−0.5, 1.0]` (outside = data errors).
   Fewer than 20 survivors → no picks.
5. Sort descending; `n_q = max(5, n // 5)`; longs = top quintile tickers
   (unique), shorts = bottom quintile iff `long_short`.
6. Filter picks to tickers with price data in the panel. No longs with
   prices → skip the rebalance (leave prior weights via ffill).

## 5. Portfolio construction (per June rebalance)

- **Long-only modes:** equal weight `1/len(longs)` over priced longs.
- **`oird_ls`:** dollar-neutral — longs sum to +0.5 (`0.5/len(longs)`),
  shorts to −0.5 (`−0.5/len(shorts)`), cash (SHY) = 1.0 → net 1.0 even when
  long/short counts differ after price filtering.
- Monthly weight frame B (NaN → 0.0 rows on rebalance months, NaN
  elsewhere) is **forward-filled between rebalances** (buy-and-hold);
  rows before the first rebalance with picks are zeroed. No intra-year
  trading.
- If NO rebalance ever produces holdings → `RuntimeError` (QF-11: never
  report a silent 0.00% "pass").
- Daily: `B_d` = monthly B forward-filled onto trading days (Convention A,
  unshifted — the runner applies its shift); trimmed to start at the first
  valid signal. `X_d` = gross returns on the self-loaded panel + SHY.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Score ties at the quintile boundary | `sort_values` default quicksort — **not stable**; boundary ties are order-dependent on the input frame. (Differs from the library's usual stable/universe-order convention — flagged.) |
| Duplicate (symbol, fyear) statement rows | Keep last by `date` |
| R&D missing | 0.0 (treated as no R&D) |
| Score outside [−0.5, 1.0] | Dropped as data error |

## 7. Rebalance schedule and execution timing

- **Annual, June month-ends** (Fama-French convention), from month-ends
  ≥ 2015-01-31. Buy-and-hold between rebalances.
- **Execution:** Convention A daily weights (unshifted monthly ffill);
  the runner's shift makes June signals effective the next trading day.
  (`__main__` consumes `res.equity` directly without an extra shift.)
- **Turnover:** annual rotation; the screen is drawn from ~75 names passing
  filters per rebalance in the fixed-coverage era (each "quintile" is a
  concentrated 13–15 stock portfolio, not a broad factor).

## 8. Warmup, validity, and start of track record

- `min_history_months = 15` passed to `Algo.__init__`.
- First eligible rebalance: June 2015 at the earliest (months filtered to
  ≥ 2015-01-31); the track record starts at the first June rebalance that
  produces priced picks (2015-06-30 in the reference data).
- **Panel contract:** `PIT_MANAGED_UNIVERSE = True` — exempt from the
  runner's common-valid-period trim. Does **not** override
  `prepare_panel`; instead `run()` **self-loads its own price panel**
  from the declared parquet source, so the panel contract is effectively
  moot. (`required_tickers()` documents the candidate universe for
  discovery only — post-PR-#53 these are NOT unioned into the runner
  panel.)

## 9. Reference results (for validation, not for fitting)

From the docstring DRAWDOWN ANATOMY, window **2015-06-30 → 2026-10-09**:

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `opinc_assets` | 11.36% | 0.61 | −34.13% |
| `oird_assets` | 14.06% | 0.74 | −32.17% |
| `oird_ls` | 3.48% | 0.51 | −20.14% |

These are the **2026-10-18 re-run** (fundamentals cache covering 909
symbols; PR-#53 declare-then-use panel regression fixed the same day).
The 2026-10-12 print (all three modes negative: −4.94%/−2.94%/−1.13%
CAGR) is **superseded** — it was a data-coverage artifact (330-symbol
cache), not a verdict on the measure. Lesson recorded in the docstring:
judge the economics only with the coverage gap closed.
`data/profitability_validation.csv` is written by `__main__`. (Nov 2026:
`__main__` now attaches the SHY cash leg from `taa_prices.csv` before
calling `run()` — `run()` requires the cash leg in the passed panel, as
the runner supplies it, and the standalone entry point previously
crashed with RuntimeError on the SPY-only panel.)

## 10. Known deviations from the paper

1. **PIT S&P 500 (large-cap) universe** vs the paper's CRSP/Compustat
   (survivorship-controlled via `investable_universe`).
2. **Simple (Net Income + R&D) add-back** vs the paper's more complex R&D
   capitalization/amortization (the paper shows the simple add-back
   captures most of the improvement). **Plus the §4 flag:** implemented on
   net income, not gross profit/operating income, because the annual cache
   lacks those fields.
3. **Annual June rebalance** matches Fama-French.
4. **Price panel is unadjusted** (dividends missing ~1.5–2pp/yr) per the
   docstring.

## 11. Pseudocode

```
INPUT: PIT annual fundamentals (netIncome, R&D, totalAssets per symbol/fyear);
       self-loaded daily Close panel for S&P 500 candidates + SHY (runner panel)
for each June month-end rdate >= 2015-01-31:
    fyear = rdate.year - 1
    members = members_on("sp500", rdate)
    f = fundamentals[fyear & symbol in members]; drop nulls; totalAssets > 0
    if len(f) < 20: continue
    score = (netIncome + R&D)/totalAssets   # oird modes
          = netIncome/totalAssets            # oi mode        <-- CODE: net income, not OI/GP
    f = f[(score >= -0.5) & (score <= 1.0)]
    if len(f) < 20: continue
    sort desc; n_q = max(5, len(f)//5)
    longs = top n_q symbols; shorts = bottom n_q symbols (long_short only)
    keep only symbols with price data; if no longs: continue
    B[rdate] = EW over longs                          # long-only
    B[rdate] = {longs: +0.5/n_l, shorts: -0.5/n_s, SHY: 1.0}   # long-short
B = B.ffill().fillna(0); zero rows before first successful rebalance
if no rebalance ever picked: raise RuntimeError
DAILY: B_d = B forward-filled on trading days from first valid signal (Convention A, unshifted)
```

**Ambiguity flags (code-vs-docstring) — FOLLOW THE CODE:**
- **Measurement:** the modes are NAMED for the paper's Operating Income
  measures ("Operating Income / Assets", "(OI+R&D)/Assets"); the CODE
  computes `(netIncome + researchAndDevelopmentExpenses)/totalAssets`
  and `netIncome/totalAssets` (`_load_fund` is explicit that the annual
  cache lacks operatingIncome). Since Nov 2026 this NI-for-OI proxy is
  disclosed in the docstring (SOURCE deviation 5) and in the registry
  labels, which name the computed NI measures. Spec documents the
  net-income implementation.
- The docstring SOURCE section frames the contribution as "(GP+R&D)/Assets
  vs plain GP/Assets" — the paper's framing — while the implementation is
  net-income-based per the cache constraint. Do not present this build as
  validating the paper's GP-based measure.
- Quintile-boundary score ties use pandas default (unstable) quicksort —
  not the deterministic tie-break used elsewhere in the library.
