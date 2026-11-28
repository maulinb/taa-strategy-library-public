# strategy_dmft — Dynamic Inclusion and Bounded Multi-Factor Tilts (Garrone, 2026)

Builder-grade implementation spec. Source of truth for the code:
`strategy_dmft.py` (root). Sandbox original (record):
`research/sandbox/sandbox_strategy_dmft.py` (untracked in git, disk only).

## 1. Source

- **Paper / author:** Roberto Garrone (Univ. of Milan-Bicocca),
  "Dynamic Inclusion and Bounded Multi-Factor Tilts for Robust
  Portfolio Construction", arXiv:2601.05428 (Jan 2026, updated
  Aug 2026); also SSRN 6044974.
  URL: https://arxiv.org/html/2601.05428v1
- **Replication status:** LABELED RECONSTRUCTION. The paper publishes
  the full rule skeleton (eligibility, factor definitions, tilt
  formula, rebalance cadence) but gives only parameter SYMBOLS with
  "standard ex-ante values" — every numeric choice is a labeled
  choice of ours (L1–L8, §2/§5). The paper's IR-based factor-weight
  calibration (its Algorithms 4–5) is explicitly NOT used in its own
  reported results and is NOT implemented.
- **Validation status:** MECHANICS-VALIDATED (§9). The paper claims
  robustness, NOT outperformance, and publishes no headline
  risk-adjusted numbers to match. Do not oversell this strategy: on
  our panel the tilted book is statistically indistinguishable from
  its own equal-weight skeleton at portfolio level (§9).
- **Promotion:** 2026-10-22 at Maulin's direction (the
  promote-genuinely-work set), after the recalibration ledger
  (2026-10-22) classified the sandbox build MECHANICS-VALIDATED with
  no fix needed. Promotion changes were plumbing plus ONE compliance
  fix — last-trading-day month-ends (§7) — isolated at −0.02pp CAGR
  on the base mode (§9). No rule, threshold, or universe changes.

## 2. Modes

| Mode | Cadence | Liquidity cap | Meaning |
|---|---|---|---|
| `dmft_base` | Semi-annual (Jun/Dec month-ends) | No | The paper's headline rule. |
| `dmft_monthly` | Monthly | No | Cadence ablation of the same rule. |
| `dmft_smallcap` | Semi-annual (Jun/Dec month-ends) | Yes | The paper's small-cap liquidity-cap variant, labeled-adapted to the S&P 500 book (§5 step 7). Measured: the cap never binds, so this mode equals `dmft_base` to float noise (max weight diff ~1e-18) (§9). |

Registry: `DMFT_MODE_REGISTRY` in `strategy_dmft.py`, aliased as
`MODE_REGISTRY`. Modes are never collapsed: each mode is its own row
everywhere.

### Labeled numeric choices (all modes unless noted)

| Label | Parameter | Value | Note |
|---|---|---|---|
| L1 | H_min (min price history) | 252 trading days | Eligibility gate |
| L1 | L_ADV (dollar-volume lookback) | 63 trading days | Eligibility gate |
| L1 | ADV_min | $2,000,000 / day | Mean dollar volume over L_ADV |
| L2 | Winsorize p | 0.02 | Clip each raw factor signal to its [2%, 98%] cross-sectional quantiles |
| L3 | ROE | TTM net income / latest book equity | PIT (§4) |
| L3 | GrossMargin | TTM gross profit / TTM revenue | PIT |
| L3 | DebtToAssets | latest total debt / latest total assets | PIT; enters QUAL negated |
| L4 | lambda (tilt strength) | 0.5 | Multiplier = clip(1 + 0.5·z, 0.5, 1.5) |
| L4 | m_min / m_max | 0.5 / 1.5 | Bounded tilt |
| L5 | Semi-annual months | June, December | Month-end rebalances |
| L6 | kappa / gamma / c_max (smallcap only) | 1.0 / 0.5 / 5% | Liquidity cap (§5 step 7) |
| L7 | Fundamentals staleness limit | not implemented | PIT panels already enforce acceptedDate ≤ T (deviation, §10) |
| L8 | Costs | 0 bp | Execution at the rebalance close, applied next day (§6) |

### Per-mode parameters — `dmft_base`

| Parameter | Value |
|---|---|
| cadence | semiannual (rebalance months {6, 12}) |
| liqcap | False |
| lambda / m_min / m_max | 0.5 / 0.5 / 1.5 |
| H_min / L_ADV / ADV_min | 252 / 63 / $2M |
| winsor_p | 0.02 |
| cost_bps | 0 |
| tickers.universe_panel | sp500_ohlcv.parquet |
| tickers.membership | membership/sp500.csv |

### Per-mode parameters — `dmft_monthly`

Identical to `dmft_base` except:

| Parameter | Value |
|---|---|
| cadence | monthly (every month-end) |

### Per-mode parameters — `dmft_smallcap`

Identical to `dmft_base` except:

| Parameter | Value |
|---|---|
| liqcap | True |
| kappa / gamma / c_max | 1.0 / 0.5 / 0.05 |

## 3. Universe and ticker roles

- The universe is DYNAMIC and point-in-time — there is no fixed
  ticker list. Per-mode `tickers` dicts carry two roles:
  `universe_panel = "sp500_ohlcv.parquet"` (the 786-ticker daily
  OHLCV panel whose columns bound the tradable names) and
  `membership = "membership/sp500.csv"` (PIT S&P 500 membership).
- At each rebalance date T a name is a CANDIDATE iff it was an
  S&P 500 member on T (`data.investable_universe.members_on("sp500",
  T)`: date_added ≤ T and (date_removed empty or > T)) AND it is a
  column of the price panel AND its month-end close at T is finite.
- Candidates must then pass the dynamic-inclusion gate (§5 step 1).
  Average held names ≈ 474 (≥ 400 on every day of the validated run);
  502 names held at the last rebalance (2026-06-30).
- Known coverage caveat (shared with the whole single-stock PIT
  family): the price panel covers 786 of the ever-members and the
  PIT fundamentals file misses many delisted names; names without
  coverage simply cannot be held. Fundamentals-missing members are
  NOT dropped — their VAL/QUAL signals default to neutral 0 (§5
  step 3), exactly as the paper specifies.

## 4. Data

- **Prices/volume:** `data/sp500_ohlcv.parquet` (builder
  `data/pull_ohlcv.py`, registered in `data/ensure_cache.py`). The
  strategy reads the `Close` field and computes dollar volume as
  `Volume × Close` (zeros → NaN). Panel: 2015-01-02 → 2026-10-09 on
  the current cache, 786 tickers. Index de-duplicated (first kept),
  sorted, normalized to `datetime64[ns]` at load.
- **PIT fundamentals:** `stock_pit.build_panels` over
  `data/fundamentals_pit_q.csv` (builder
  `data/pull_fundamentals_pit.py`, registered). Seven panels are
  requested, each a month-end × ticker frame built with
  `pd.merge_asof` on availability (a quarter's values are usable at
  T only if its `acceptedDate ≤ T` — no lookahead):

  | Panel | kind | Field |
  |---|---|---|
  | book | lvl | totalStockholdersEquity |
  | debt | lvl | totalDebt |
  | assets | lvl | totalAssets |
  | shares | lvl | weightedAverageShsOutDil |
  | ni_ttm | ttm (4-quarter sum) | netIncome |
  | gp_ttm | ttm | grossProfit |
  | rev_ttm | ttm | revenue |

  `lvl` = latest fiscal quarter; `ttm` = sum over the last 4 quarters
  (requires 4 consecutive valid quarters; availability = max
  acceptedDate of the 4).
- **Market cap:** `stock_pit.mcap_panel(shares_panel, month-end
  closes)` = PIT shares × close(T), aligned on common tickers.
- **Membership:** `data/membership/sp500.csv` (builder
  `data/pull_membership.py`, registered), consumed via
  `members_on`, which ensure_cache's the file itself.
- **ensure_cache:** the strategy calls `ensure_cache` for
  `sp500_ohlcv.parquet` (at price load), `fundamentals_pit_q.csv`
  (before building panels — `stock_pit` reads the file directly),
  and `membership/sp500.csv` (at data load). All three were ALREADY
  registered; no registry change was needed for this promotion.
- **stock_pit pickle cache caveat:** `build_panels` caches its result
  in `data/stock_pit_panels.pkl` under a key of (cache version, spec
  names) that IGNORES the `months` argument. `_load_panels` therefore
  compares the returned panels' index with the requested months and
  force-rebuilds once on mismatch — without this guard, panels cached
  under calendar month-end labels would silently defeat the §7
  month-end fix. The pickle is a derived internal of `stock_pit`,
  not a registered ensure_cache cache.

## 5. Signal pipeline (per rebalance date T)

T ranges over the mode's rebalance dates (§7). All inputs use data
available at the close of T.

1. **Dynamic-inclusion gate (L1).** For each candidate (§3):
   - price history: count of non-NaN closes in the last 252 trading
     days (≤ T) must be ≥ 252;
   - liquidity: mean dollar volume over the last 63 trading days
     (≤ T) must be ≥ $2M.
   If fewer than 10 names pass, the rebalance is skipped: the row
   stays 0.0 in `monthly_w`, so the book carries zero weights until
   the next successful rebalance (it does NOT hold previous weights).
   In practice this never triggers on this universe (~474 pass).
2. **Raw factors** over the eligible set E:
   - MOM (12-1): `me_close[T-1m] / me_close[T-12m] − 1` on month-end
     closes (the month-end panel of §7, shifted by 1 and 12 rows).
   - VAL: `book[T] / mcap[T]`.
   - QUAL components: ROE = `ni_ttm / book`; GrossMargin =
     `gp_ttm / rev_ttm`; −DebtToAssets = `−(debt / assets)`.
     (Divisions by zero → NaN.)
3. **Winsorize + z-score** each raw signal cross-sectionally over E:
   drop NaN, clip to the [2%, 98%] quantiles, then
   `z = (w − mean) / std` (sample std). Zero-variance or empty →
   all-zero z. Names whose raw signal was NaN (e.g. missing
   fundamentals) get z = 0.0 (neutral — no imputation, no dropping).
   QUAL is formed as `z( z(ROE) + z(GrossMargin) + z(−DTA) )` — the
   three component z-scores are summed and the sum is itself
   winsorized + re-standardized (L3), so QUAL enters the composite
   as a proper z-score.
4. **Composite:** `z_i = (zMOM_i + zVAL_i + zQUAL_i) / 3`
   (equal factor weights α_f = 1/3; the paper constrains α_f ≥ 0,
   Σα_f = 1 and reports the equal-weight composite).
5. **Bounded tilt (L4):** multiplier `m_i = clip(1 + 0.5·z_i, 0.5,
   1.5)`; raw weight `u_i = (1/|E|)·m_i`; final `w_i = u_i / Σu`.
   NOTE the clip is applied BEFORE the final normalization, so the
   realized max weight can slightly exceed 1.5× equal weight when
   the average multiplier is < 1 (measured max over the run:
   w_max·|E| = 1.52; average max single-name weight 0.317% vs
   0.211% for pure EW — the tilts bind at name level).
6. **Hold** the weights until the next rebalance (daily B is the
   month-end decision frame forward-filled over trading days).
7. **`dmft_smallcap` only — liquidity cap (L6):** with ADV_i the
   63-day mean dollar volume (missing → cross-sectional median),
   cap `c_i = min(0.05, 1.0·(ADV_i / ADV_median)^0.5)`, then
   iterative cap-and-redistribute (≤ 20 passes: names above cap are
   set to cap, the remainder rescaled to `1 − Σ capped`; final
   renormalize). On the S&P 500 book this never binds: the largest
   tilted weight is ~0.35% and the smallest cap ≈ 5%·(ADV ratio)^0.5
   stays far above every weight, so the output equals step 5 exactly.

## 6. Accounting

- `X` = gross daily price relatives per name (`pct_change + 1`,
  NaN → 1.0). Portfolio daily return `Σ_i B_{i,t-1}·(X_{i,t} − 1)`;
  equity = cumprod(1 + return), starting at 1.0 on the first
  rebalance day.
- **Convention A:** the returned `B` is decision-date aligned (the
  weights decided at close T are the row AT T); the single
  `B.shift(1)` is applied only inside the accounting (and by the
  runner). There is NO inner shift on the returned B — the CI test
  asserts runner-style recomputation reproduces the standalone
  equity to <1e-9.
- Costs: 0 bp in every mode (L8). Measured turnover is low:
  gross weight change ≈ 0.29/yr for the semi-annual modes
  (≈0.15/yr half-turnover) and ≈0.70/yr for monthly.
- Stats convention (`__main__` and CI test): CAGR =
  `equity[-1]^(252/n) − 1`; Sharpe = mean/std of daily equity
  returns × √252 (sample std); MaxDD = min of equity/cummax − 1.

## 7. Panel contract / warmup / month-ends

- Class declares `SELF_LOADING = True`: the runner's panel is
  ignored; everything self-loads via ensure_cache (§4).
- **Month-ends are LAST TRADING DAYS** (AGENT_PROCEDURES §2.2):
  every month-end object — the month grid, the month-end close
  panel `me_close`, the market-cap panel, and the PIT fundamental
  panels (built on the same month grid, so fundamentals must
  satisfy acceptedDate ≤ the trading day T) — is produced with
  `trading_calendar.month_end(closes, "last")`, i.e. the
  `resample("ME").last()` VALUES relabeled to the last trading day
  present in each month. The sandbox used calendar labels
  (`resample("ME")`); the fix and its isolated effect are in §9.
- The month grid starts at the 2016-01 period (filter on the month
  PERIOD, so the Jan-2016 month-end — trading day 2016-01-29 — is
  kept even though it precedes Jan 31).
- Warmup / first weights: a name needs 252 trading days of price
  history to be eligible, and MOM needs 12 month-end closes, so:
  `dmft_monthly` first rebalances 2016-01-29 (n = 2691 days);
  the semi-annual modes first rebalance at the Jun-2016 month-end,
  2016-06-30 (n = 2585 days). The result series is sliced from the
  first rebalance that produced weights — NO weights (and no
  zero-filled "cash" rows) are emitted before it. Every emitted
  day is fully invested (weights sum to 1.0, long-only).

## 8. Runner behavior

- `run(price_df=None)` ignores the passed panel (SELF_LOADING) and
  returns a `DmftResults` dataclass with `B`, `X`, `equity` — the
  real per-name B/X for every mode (no synthetic encoding; there is
  no cost term to hide, L8 = 0 bp).
- `from_registry(mode)` is a `@staticmethod`: lowercases the mode,
  raises `ValueError` on unknown modes, copies the registry dict
  (`.copy()`), and constructs `Dmft(cadence=..., liqcap=...,
  mode=...)`; the instance also keeps its own `.config` copy.
- Data is loaded once per instance and cached (`self._cache`):
  one `_data()` build serves the whole run (the first build on a
  cold/mislabeled stock_pit pickle cache may take ~90s for the
  one-time panel rebuild of §4; warm runs ≈ 10s per mode).

## 9. Validation

Standalone `__main__`, current caches. Sample ends 2026-10-09
(last close in the panel).

**Sandbox build (calendar month-end labels), reproduced 2026-10-22
before promotion:**

| Mode | CAGR | Sharpe | MaxDD | n |
|---|---|---|---|---|
| dmft_base | 10.72% | 0.64 | −40.31% | 2585 |
| dmft_monthly | 11.60% | 0.69 | −40.10% | 2690 |
| dmft_smallcap | 10.72% | 0.64 | −40.31% | 2585 |

**Root build (last-trading-day month-ends), 2026-10-22:**

| Mode | Window | CAGR | Sharpe | MaxDD | n |
|---|---|---|---|---|---|
| dmft_base | 2016-06-30 → 2026-10-09 | 10.70% | 0.64 | −40.31% | 2585 |
| dmft_monthly | 2016-01-29 → 2026-10-09 | 11.60% | 0.69 | −40.08% | 2691 |
| dmft_smallcap | 2016-06-30 → 2026-10-09 | 10.70% | 0.64 | −40.31% | 2585 |

Month-end-fix delta (isolated by a before/after prototype with
identical code): base/smallcap −0.02pp CAGR, Sharpe/MaxDD
unchanged; monthly CAGR/Sharpe unchanged, MaxDD +0.02pp, start one
trading day earlier (2016-01-29 vs the calendar build's first
emitted day). Nothing else moved — the verdict is unchanged.

**EW benchmark (same window as base):**

| Benchmark | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| Sandbox benchmark: EW over ALL PIT members, semi-annual, no gate | 10.86% | 0.65 | −40.09% |
| Gated ablation: same gate + semi-annual cadence, λ = 0 (tilts off) | 10.72% | 0.64 | −40.11% |

The first row IS the sandbox-era reported EW figure — its
construction (ungated all-member EW) reproduces it EXACTLY on
trading-day labels as well (all three numbers, same n = 2585 and
window). Read honestly: the tilted base (10.70%) beats NEITHER
comparator — it does NOT beat its own equal-weight skeleton
(10.72% gated ablation). That is the paper's
design, not a defect — bounded tilts (≤1.5×) on a ~474-name base
diversify away at portfolio level while binding at name level
(avg max weight 0.317% vs 0.211% EW). Behavioral checks: (1) tilts
bind — PASS; (2) concentration ≤ cap-weight — PASS trivially (EW
base); (3) semi-annual turnover ≈0.15×/yr half-turnover — PASS;
(4) monthly shows higher turnover (0.70 vs 0.29 gross/yr) with
similar gross return — turnover part PASS, but monthly actually
BEAT base by +0.90pp CAGR on this sample, so the paper's
cadence-cost expectation is NOT confirmed (MIXED, as in the
sandbox). `dmft_smallcap` == `dmft_base` to float noise (max
|ΔB| ~1e-18, from the cap path's renormalization — asserted in
the CI test): the 5% liquidity cap
never binds on the S&P 500, as expected; the mode exists because
the paper specifies the variant, and its S&P 500 adaptation is
labeled (L6).

## 10. Drawdown anatomy (observed, root build)

- **2020 COVID (worst):** peak 2020-02-12 → trough 2020-03-23,
  −40.31% (base/smallcap; monthly −40.08%); recovery 2020-11-09.
  The Dec-2019 book is held through the crash (no rebalance until
  Jun-2020) with the MOM leg long pre-crash winners; the book
  tracks its EW skeleton down. Calendar-2020 still +10.91%.
- **2022 rate shock:** −22.34% intra-year, trough 2022-09-30,
  calendar-2022 −12.78%. Value/quality legs cushion, momentum
  whipsaws — net roughly neutral vs EW; the design has no
  systematic-drawdown defense.
- **2018 Q4:** −20.39% intra-year, trough 2018-12-24,
  calendar-2018 −9.92%; the Jun-2018 book rides the selloff, the
  Dec-2018 rebalance re-tilts at the lows; 2019 returned +27.55%.

## 11. Deviations and labeled choices (summary)

- All numeric parameters are labeled (L1–L8, §2) — the paper gives
  symbols only.
- L6: the paper's small-cap variant targets a small-cap universe;
  ours applies its liquidity-cap formula as an overlay on the
  S&P 500 tilted book (it never binds there — disclosed, §9).
- L7: no fundamentals-staleness limit; the PIT panels' acceptedDate
  discipline substitutes.
- QUAL's re-standardization after summing component z-scores (L3)
  is our reading of the paper's composite construction.
- The IR-based factor-weight calibration (paper Algorithms 4–5) is
  not implemented — the paper does not use it in its own results.

## 12. Maintenance

Modifying this strategy's logic, thresholds, universe, rebalance
cadence, liquidity cap, or data sources MUST update, in the same
change: this spec (§§2–9), the file's 7-section docstring, the CI
test if any asserted number moves, and the paper-map rows'
`results_comparison` if the validation story changes. Stale docs
are worse than no docs — mark "needs review" rather than leaving
wrong numbers.
