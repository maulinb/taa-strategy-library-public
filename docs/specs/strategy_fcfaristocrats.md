# Implementation Spec — S&P Quality FCF Aristocrats (free-cash-flow quality screen)

**File:** `strategy_fcfaristocrats.py` (class `FCFAristocrats`)
**Source:** S&P Dow Jones Indices, "S&P Quality FCF Aristocrats Indices"
methodology (2024). Index released 2024-09-23 (per Pacer LCOW factsheet);
SSGA UCITS factsheet (Jan 2025) gives index ticker SP5QFAUN, 100
constituents, inception 2024-12-06. Public methodology summaries used (the
full SPDJI methodology PDF sits behind spglobal.com, unreachable from this
environment): SSGA SPDR Quality Aristocrats fund supplements; Pacer LCOW
factsheet (data as of 12/31/25); Pacer SEC N-CSR filing for the S&P SmallCap
600 Quality FCF Aristocrats sibling (shared FCF framework).
**Replication status:** LABELED RECONSTRUCTION — the screen, the two 5-year
ratios, the top-100 selection, the mcap×score weighting and the caps are from
the public methodology; the exact formula combining the two 5-year averages
into the FCF Score is NOT disclosed in any accessible source, so the
rank-based score below is OUR SPEC.
**Spec scope:** the single mode. Registry note: parameters live in
`MODE_PARAMS`; `from_registry` reads `MODE_PARAMS`; `MODE_REGISTRY` maps the
mode to the class.

## 1. Modes

| Mode | Rule |
|---|---|
| `fcfaristocrats` | 10y positive-FCF screen → rank by FCF Score → top 100 → market-cap × FCF-Score weights with 5%/40%/60% caps → semi-annual reconstitution |

## 2. Universe (exact tickers and roles)

- **Ticker roles:** none — `tickers: {}` (empty). This is a
  **PIT_MANAGED_UNIVERSE** point-in-time stock picker: the universe is the
  PIT S&P 500 membership (`data/investable_universe.py`, `members_on("sp500",
  tstr)`) intersected with price availability each reconstitution date. The
  number of names varies by date (coverage recorded per rebalance in
  `self._coverage[T] = (n_members, n_qualifiers)`).
- **Exclusions:** the Real Estate sector is excluded (per methodology). The
  methodology ALSO excludes selected Financials industries (banks,
  insurance, …) — the repo has only sector-level (not industry-level)
  mapping, so those exclusions are NOT implemented (documented deviation).

## 3. Data inputs and point-in-time timing

- **Prices:** `data/sp500_ohlcv.parquet` (daily OHLCV panel for S&P 500
  ever-members), loaded by the strategy itself via `stock_pit.load_ohlcv()`.
- **Fundamentals (PIT):** `data/fcfaristocrats_pit.parquet` (monthly PIT FCF
  panel: `fcf_margin5`, `fcf_roic5`, `fcf_pos10`, `fcf_posrun`,
  `fcf_knownyrs`), built by `data/build_fcfaristocrats_cache.py` (registered
  in `data/ensure_cache.py`). FCF panel runs 2016-01 → 2026-09.
- **Fiscal-year FCF:** FY FCF = sum of 4 quarterly (operatingCashFlow −
  capitalExpenditure) from PIT quarterly statements with `acceptedDate ≤ T`;
  STRICT rule — all 4 quarters must be non-null or the year is dropped.
- **Sector map:** `data/sp500_sectors.csv` — a CURRENT snapshot
  (Morningstar-style sector names), NOT point-in-time (accepted limitation;
  sector changes are rare).
- **Market cap:** PIT diluted shares outstanding (`lvl_shares` panel) ×
  close(T) — total market cap. The methodology uses FLOAT-adjusted market
  cap; float data is unavailable (documented deviation).
- **Survivorship caveat (Oct 13, 2026):** membership is PIT, but the price
  panel covers only a subset of the 1177 ever-members. Bias direction is
  genuinely ambiguous: all 70 excluded 2016 names were takeovers/delistings
  — missed takeover premiums (would LIFT the backtest) vs dodged
  bankruptcies (would DRAG it). Do not treat the CAGRs below as upper or
  lower bounds.
- **FMP PIT sparsity caveat:** FMP PIT quarterly cash-flow history is
  structurally sparse before FY2012 (67–249 symbols with any cash-flow rows
  in 2005–2010 vs 1464+ from 2012), so the strict 10-year screen cannot be
  evaluated before ~2022. Per the build spec ("use the longest available"),
  the screen is: every KNOWN fiscal year positive AND ≥ `MIN_KNOWN_YEARS = 5`
  known years (the ≥ 5 floor mirrors the SmallCap 600 FCF Aristocrats
  sibling's minimum threshold). This equals the methodology's strict screen
  whenever 10+ years are known (binds from ~2022). Pre-2022 qualifiers are
  weaker "aristocrats" (5–9 year runs) — the backtest's early years carry
  this caveat.
- **Costs:** `GAMMA = 0.0002` (2bps half-turnover, from `stock_pit`), applied
  in `sp.execute_next_open`.

## 4. Signal computation (per reconstitution date T — March/September reference month-ends)

1. **Rebalance calendar:** months {3, 9} (`REBAL_MONTHS`); the methodology
   reconstitutes as of the close on the third Friday of April/October on
   March/September reference data — simplified here to the reference
   month-ends, mapped to the last trading day ≤ month-end (local #200 fix;
   the shared `stock_pit.monthly_index()` helper is untouched). Weights are
   held constant between rebalances (the index lets them drift — not
   modeled).
2. **Screen:** for PIT S&P 500 members with price history at T:
   `ok_screen = (posrun == knownyrs) & (knownyrs ≥ 5)` — every known fiscal
   year positive, at least 5 known. Intersect with non-null `margin5`,
   `roic5`; drop Real Estate; drop non-positive market caps.
3. **FCF Score (LABELED RECONSTRUCTION):** the methodology does not disclose
   how the two 5-year averages combine. We rank qualifiers cross-sectionally
   on each metric (highest = best) and use the average rank fraction
   `((rank_margin + rank_roic)/2/N)`, clipped below at 1e-6, as the score for
   BOTH the top-100 selection and the mcap×score weighting.
   - `margin5` = mean(FCF/revenue) and `roic5` = mean(FCF/(total debt + total
     equity)) over the 5 latest known fiscal years; missing years → simple
     average of the remaining years (≥ 3 required), matching the
     methodology's missing-value rule.
4. **Selection:** top 100 (`TOP_N = 100`) by score, tie-broken by market cap
   (`sort_values(["score", "mcap"], ascending=[False, False])`).
5. **Weighting:** `raw = mcap × score`, normalized; then `apply_caps`
   iteratively, finest-to-coarsest: 5% single-name (`CAP_SINGLE = 0.05`),
   40% sector (`CAP_SECTOR = 0.40`), 60% industry group
   (`CAP_GROUP = 0.60`). Each pass scales breaching buckets to the cap and
   redistributes freed weight pro-rata to members not at a cap, repeating
   until no constraint binds (max 500 iterations). The industry-group
   constraint is evaluated with the SECTOR as the group proxy — it can never
   bind given the 40% sector cap (noted; the exact group-cap language could
   not be verified against the unreachable SPDJI PDF). If the cap structure
   is infeasible, weights summing to < 1 are returned rather than
   re-breaching caps.
6. Non-rebalance months: NaN rows → forward-filled (the semi-annual
   portfolio is HELD, not liquidated, between rebalances); leading NaNs →
   0 (pre-signal, trimmed by the engine).

## 5. Portfolio construction (per reconstitution date T)

- **Holdings:** top-100 FCF scorers, weight = (mcap × score), capped.
- **Concentration profile:** the mcap×score weighting keeps the mega-cap
  quality compounders that dominate this screen while the caps bound any
  single name/sector/group.
- Weights sum to 1.0 after capping (up to the infeasible-cap-structure
  exception, which never triggers in practice).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Score ties in top-100 selection | Higher market cap ranks first |
| Cap redistribution | Iterative finest-to-coarsest with pro-rata redistribution to non-capped members |
| Missing ratio years | Simple average of remaining years (≥ 3 required) |
| Score floor | Clipped below at 1e-6 |

## 7. Warmup, validity, and start of track record

- **Backtest starts 2016** (the FCF screen needs ~2006+ fundamentals; the FCF
  panel runs 2016-01 → 2026-09; the methodology's own backtest starts 2006).
- Class-level `min_history_months = 14`.
- **Panel contract:** PIT-MANAGED / SELF-PROVIDED. The class sets
  `PIT_MANAGED_UNIVERSE = True`, so the default `prepare_panel` returns the
  runner's panel untrimmed — but more fundamentally, **`run()` ignores the
  runner's panel entirely** and builds its own daily OHLCV panel from
  `data/sp500_ohlcv.parquet`. The runner must NOT trim, filter, or
  substitute the panel (trimming is pointless; the strategy never reads it).
  All signal inputs (prices, PIT fundamentals, membership, sectors) are
  loaded by the strategy itself. This is the correct contract for a PIT
  stock picker.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** semi-annual (March/September reference month-ends,
  mapped to last trading days). Weights held constant between rebalances.
- **Signal → execution:** month-end signal → **next-trading-day OPEN** via
  `sp.execute_next_open(closes, opens, B_m, gamma)` (Convention A family —
  no lookahead). `res.execution = "open"`; `res.equity_net` and
  `res.daily_turnover` are stored on the result.
- **Costs:** 2bps half-turnover (`stock_pit.GAMMA`), applied at execution.

## 9. Worked example

At the March 2024 reconstitution: 503 PIT S&P 500 members with prices; 312
pass the positive-FCF screen (≥5 known positive years, ex-Real-Estate);
ranked by average rank fraction of 5y FCF margin and 5y FCF ROIC; top 100
selected; raw weights = mcap × score (mega-cap quality compounders dominate);
5% single-name cap trims the largest; 40% sector cap binds on Technology
(rebalanced pro-rata); group cap never binds. Portfolio held unchanged
through the September 2024 reconstitution.

## 10. Reference results (for validation, not for fitting)

Measured 2026-10-13, PIT, monthly signals / next-open / 2bps, 2016 →
2026-10-09:

- `fcfaristocrats`: **17.00% CAGR / 0.91 Sharpe / −33.32% MaxDD**
  (full detail: `data/fcfaristocrats_validation_20261013.csv`; coverage
  stats per rebalance in `self._coverage`).

Runner (Nov 11 run, after the Nov 14 #100 fill-aware-X fix): **16.58%
CAGR / 0.86 Sharpe / −33.32% MaxDD** — reproduces the honest next-open
equity_net exactly (verified to machine precision). The Oct 13 standalone
figure above predates the #199/#200 month-end timing fixes; before the
fix the runner reported 16.67% / 0.87 / −33.48%.

The official index is too new (Dec 2024) for a long published track record;
S&P's education paper on the Europe sibling cites ~+150 bps/year over its
benchmark since 2006-04-30 with lower volatility and shallower drawdowns.
**The reconstruction is NOT a verified replication of official index levels**
— treat it as a labeled-reconstruction backtest. Observed episodes (our
backtest, not official index episodes): COVID crash −33.32% (peak
2020-02-19 → trough 2020-03-23, the strategy MaxDD); 2018 Q4 −18.42%;
Volmageddon −10.42%.

## 11. Known deviations from the S&P methodology

1. **FCF Score formula undisclosed** — average cross-sectional rank fraction
   is our spec (labeled reconstruction).
2. **10-year screen → longest-available adaptation** (every known FY positive
   AND ≥ 5 known years) — binds to the strict screen from ~2022; pre-2022
   qualifiers are weaker.
3. **Total market cap** instead of float-adjusted (float data unavailable).
4. **Financials sub-industry exclusions not implemented** (sector-level
   mapping only).
5. **Industry-group cap uses sector as proxy** (never binds).
6. **Sector map is a current snapshot**, not point-in-time.
7. **Reference month-ends** instead of third-Friday-of-April/October on
   March/September reference data; **weights held constant** between
   rebalances (index lets them drift).
8. **Execution:** next-trading-day open (library no-lookahead convention).

## 12. Pseudocode

```
INPUT: none from the runner (self-provided panel — §7)
closes, opens = stock_pit.load_ohlcv()          # data/sp500_ohlcv.parquet
months = monthly_index() mapped to last trading day <= month-end
panels = build_panels(full_panel_specs(), months=months)
fcf    = load_fcf_panel()                        # fcfaristocrats_pit.parquet
sector_map = load_sector_map()                   # current snapshot
for each T in months with T.month in {3, 9} and T >= fcf start:
    members = pit_members(members_on("sp500", T), closes_m, panels)
    qual = members with posrun == knownyrs >= 5, non-null margin5/roic5,
           non-Real-Estate, positive mcap
    score = avg cross-sectional rank fraction of (margin5, roic5), floor 1e-6
    picks = top 100 by (score desc, mcap desc)
    raw = (mcap * score)[picks] / sum
    w = apply_caps(raw, [(single, 5%), (sector, 40%), (sector-as-group, 60%)])
    B_m[T] = w                                    # NaN other months
B_m = B_m.ffill().fillna(0.0)                     # hold between rebalances
eq, to = execute_next_open(closes, opens, B_m, gamma=0.0002)
```
