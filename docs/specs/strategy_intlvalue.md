# Implementation Spec — Global Value Country Rotation (Faber 2012, dividend-yield proxy)

**File:** `strategy_intlvalue.py` (class `IntlValue`)
**Source:** Meb Faber, "Global Value: Building Trading Models with the 10 Year
CAPE" (2012), SSRN abstract=2129474; Cambria GVAL ETF (practitioner
implementation of country-level value).
**Replication status:** LABELED APPROXIMATION — do NOT attribute our numbers
to Faber. Valuation input (CAPE) replaced by TTM dividend yield; 8 countries
vs ~40; country ETF vs deep-value stocks.
**Spec scope:** the `IntlValue` class and its 3 registry modes.

## 1. Modes

| Mode | rule | Allocation |
|---|---|---|
| `intlvalue_cheapest1` | `cheapest1` | 100% in the single highest-yield country ETF |
| `intlvalue_cheapest2` | `cheapest2` | 50/50 in the two highest-yield country ETFs |
| `intlvalue_divyield` | `divyield` | equal-weight in the top-3 by yield (rank by yield only — no rank-weighting, no momentum filter) |

`TOP_N = {"cheapest1": 1, "cheapest2": 2, "divyield": 3}`.

## 2. Universe (exact tickers and roles)

Ticker roles (registry `"tickers"`, shared `_TICKERS` for all 3 modes):

| Role | Ticker | Market |
|---|---|---|
| `us` | SPY | United States |
| `au` | EWA | Australia |
| `ca` | EWC | Canada |
| `de` | EWG | Germany |
| `jp` | EWJ | Japan |
| `es` | EWP | Spain |
| `uk` | EWU | United Kingdom |
| `em` | EEM | Emerging markets |

**Universe note (deviation from the original assignment spec):** the spec
suggested SPY/EFA/VWO/EWJ/EWG, but EFA and VWO have no trailing-dividend-yield
history in `data/carry_divyields.csv` and are composites of the single-country
ETFs anyway; the 8 single-country ETFs above are closer to Faber's
country-level spirit. **EEM joins the ranking in Q2 2003** (inception); before
that the ranking uses the 7 available ETFs — documented, not backfilled.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes from `data/taa_prices.csv` (`_load_data`).
- **Yields:** trailing-12m dividend yield (monthly) from
  `data/carry_divyields.csv` (2000-12-31 → present, built by
  `data/pull_divyields.py` from yfinance dividends; cash dividends only —
  special distributions and buybacks are invisible, which systematically
  understates US "cheapness" vs high-payout markets).
- **Signal calendar:** the **last valid trading day of Mar/Jun/Sep/Dec**
  (`QUARTER_ENDS = {3, 6, 9, 12}`); the price panel carries NaN weekend/holiday
  rows, so a literal `tail(1)` would grab them — the code explicitly uses
  valid-trading-day month-ends (`px_valid.dropna(how="all")`).
- **Yields are known at the rebalance date** (TTM dividends through the
  quarter-end close). Yields are calendar month-ends, prices are trading-day
  month-ends — aligned **by month period** so every quarter-end finds its
  yield row.
- No currency hedging; ETF prices are USD total-return.

## 4. Signal computation (per quarter-end)

```
for each quarter-end date d present in both panels:
    avail = ETFs with valid price at d AND valid yield in yld[d's month]
    if len(avail) < top_n: continue     # no weights (not enough rankable ETFs)
    ranked = avail sorted by yield DESC  # high yield = cheap
    picks = ranked[:top_n]
    B.loc[d, picks] = 1/len(picks)
```

## 5. Portfolio construction

- Equal-weight among the top-N cheapest; 100% invested; no cash leg.
- No weights before the first valid quarter-end (**Dec 2000**).
- **Costs:** none modeled (quarterly cadence keeps turnover low by design).

## 6. Comparison-edge summary (normative)

| Decision | Rule (as coded) |
|---|---|
| Yield ranking | descending (high yield = cheap) |
| Rankability | valid price AND valid yield at the quarter-end |
| Tie handling | Python `sorted` stability on the avail list order (ticker order); no explicit tie-break documented — rare |
| EEM pre-2003 | excluded, not backfilled |

## 7. Warmup, validity, and start of track record

- First valid quarter-end Dec 2000; no weights before.
- `run()` accepts (a) `None` → loads both from cache, (b) a
  `(prices, yields)` tuple (old behavior), or (c) a price-only DataFrame →
  yields loaded from `data/carry_divyields.csv` (Oct-12-2026 fix: the old code
  unpacked `prices, yields = S` and crashed on a price-only DataFrame).
- **Panel contract (Oct 18, 2026):** the class does **not** override
  `prepare_panel` and sets neither `PIT_MANAGED_UNIVERSE` nor `SELF_LOADING`,
  so the runner applies the **default contract — trim to the common valid
  period** (`panel.dropna(how="any")`). (Note: `run()` can bypass the runner
  panel entirely by loading its own CSVs; the contract governs the panel the
  runner hands in.)

## 8. Rebalance schedule and execution timing

- **Quarterly.** Signal at quarter-end (Mar/Jun/Sep/Dec) close; weights apply
  from the **next trading day** (no lookahead). Forward-filled daily between
  signals. `run_daily_direct` starts the daily panel at the first signal date.

## 9. Worked example

At 2022-12-30 quarter-end, yields: EWP 4.1%, EWU 3.9%, EWA 3.7%, EWC 3.2%,
EWG 2.9%, EWJ 2.4%, EEM 2.2%, SPY 1.6%.

- `intlvalue_cheapest1`: 100% EWP.
- `intlvalue_cheapest2`: 50% EWP / 50% EWU.
- `intlvalue_divyield`: 33.33% EWP / 33.33% EWU / 33.33% EWA.

## 10. Reference results (for validation, not for fitting)

- Drawdown anatomy (observed 2000-12-29 → 2026-10-09): calendar-2008 returns
  cheapest1 −17.75%, cheapest2 −21.23%, divyield −24.41% (SPY ~−37%);
  full-window MaxDDs −37.8% / −37.2% / −38.5%. 2013–2021 CAGRs: cheapest1
  4.42%, cheapest2 7.75%, divyield 6.75% vs SPY ~13.4% (structural
  anti-US tilt: buybacks invisible to the yield proxy).
- Strategy-specific validation: `data/intlvalue_validation.csv` (written by
  `__main__`). Paper-map row pending (add on next map update); full-library
  figures pending the next full run.

## 11. Known deviations from Faber (labeled approximation)

1. **Signal:** TTM dividend yield instead of 10-year CAPE (no country CAPE
   feed exists in the repo; `data/cape_monthly.csv` and
   `data/shiller_cape_monthly.csv` are US-only). Dividend yield is a noisy
   value proxy — confounds price-beaten-down cheapness with structurally high
   payout ratios.
2. **Universe:** 8 ETFs, not ~40 countries. Single-country concentration is
   high (cheapest-1 is routinely 100% in one small market).
3. **Holdings:** cap-weighted country ETFs, not deep-value stocks within
   countries (GVAL).
4. **Rebalance:** quarterly (matches Faber's slow-moving signal spirit).

## 12. Pseudocode

```
INPUT: daily closes for the 8 country ETFs; monthly TTM dividend yields
for each quarter-end d (Mar/Jun/Sep/Dec, last VALID trading day):
    avail = {t : price(t,d) valid and yield(t, month(d)) valid}
    if |avail| < top_n: continue
    picks = top_n of avail by yield, descending
    w[picks] = 1/top_n                        # equal-weight
store decision-date weights; apply from next trading day; ffill daily
```
