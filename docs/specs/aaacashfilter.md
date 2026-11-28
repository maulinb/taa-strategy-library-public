# Algorithm Strat: Adaptive Asset Allocation with Cash Filter — PortfoliosLab (aaacashfilter)

Source: PortfoliosLab standing tool page, "Adaptive Asset Allocation
with Cash Filter" (no paper, no author, no publication year; page
last updated Oct 30, 2026, read in full 2026-10-30).
URL: https://portfolioslab.com/portfolio/adaptive-asset-allocation-cash-filter
Build: `research/sandbox/sandbox_strategy_aaacashfilter.py`, promoted
to repo root as `strategy_aaacashfilter.py` on 2026-10-31.
Status: LABELED RECONSTRUCTION of a fully specified practitioner
rule. The ranking, selection, cash-filter and rebalancing rules are
stated exactly on the page; the min-volatility implementation details
it leaves open are inferences, labeled D1–D3 in the strategy
docstring — they are not PortfoliosLab's words.
Literature: no paper PDF exists for this standing tool page; no
`docs/literature/` folder or PDF was found for it as of 2026-10-31.
Verdict: promote-recommended (validation below).

This is the cash-filter VARIANT of the AAA family, not a new family.
The library already holds `adaptiveaa` (ReSolve, no cash filter),
`aaa2`, `paaa`, and `kda`. Differences vs `adaptiveaa`, confirmed by
reading `strategy_adaptiveaa.py`: (a) universe — 9 ETFs here vs 10
there; (b) cash filter — present here, explicitly absent there
("No cash filter — the top five are always held"); (c) weighting —
min-variance on a trailing-63-day daily-return covariance here vs
min-variance on 126-day correlations combined with 20-day
volatilities there.

## Universe

Exactly 9 ETFs, fixed (no point-in-time membership, no additions or
substitutions):

| Role | Ticker | Asset class |
|---|---|---|
| US large caps | SPY | US equities |
| Nasdaq-100 | QQQ | US growth equities |
| US small caps | IWM | US small-cap equities |
| US real estate | IYR | US REITs |
| Developed markets | EFA | Developed ex-US equities |
| Emerging markets | EEM | Emerging-market equities |
| Gold | GLD | Gold |
| Commodities | DBC | Broad commodities |
| Long-term Treasuries | TLT | US long-duration Treasuries |

Cash leg: BIL (SPDR Bloomberg 1–3 Month T-Bill ETF). The page's cash
leg is ^CASHX, a money-market index, not a tradable ETF and not
downloadable as an ETF price series; BIL is the library's standard
cash proxy (inference D3). BIL starts May 2007, which is why the
evaluation window starts ~Nov/Dec 2007 rather than Feb 2006. Using
BIL slightly understates money-market yield (expense ratio,
T-bill-only) and, before May 2007, no cash leg exists at all —
hence the later start, not a zero-filled cash series.

## Data inputs

- Daily adjusted closes for all 10 tickers (9 funds + BIL), Yahoo
  via the runner panel (`DATA_SOURCES["yahoo"]` lists all 10;
  `fmp`, `fred`, `parquet`, `csv` are empty). The strategy is NOT
  self-loading (`SELF_LOADING` is not set): it consumes the runner's
  panel through `run(S)`. Its standalone `main()` downloads the
  same tickers from Yahoo via yfinance into a throwaway
  `/tmp/aaacashfilter_daily.parquet` cache for validation only;
  that path is not part of the library data contract.
- No `ensure_cache()` call: like its sibling `strategy_adaptiveaa.py`,
  this is a runner-panel strategy — the declared `DATA_SOURCES`
  Yahoo tickers are the data contract, and no repo `data/` cache
  file is required or read by `run()`. (Reported as a §4.2
  checklist deviation with this justification, not a silent skip.)
- Price type: absolute closes (`PRICE_TYPE = "absolute"`).
- `min_history_months = 8` (base-class constructor argument).

## Signal computation

All signals are computed at month-end closes, from daily data only.
No intraday data, no forecasts, no lookahead.

1. Month-ends: last trading day of each calendar month — the last
   row per calendar month of the funds panel after dropping
   all-NaN rows (`groupby(index.to_period("M")).tail(1)`).
2. 6-month momentum (inference D4: 126 trading days): for each fund,
   `mom = price[last] / price[126 days earlier] - 1`, i.e.
   `hist.iloc[-1] / hist.iloc[-self.mom_days - 1] - 1`. Funds with
   a missing momentum value are dropped from that month's ranking.
   A month produces no signal unless at least `top_n` (5) funds have
   valid momentum.
3. Ranking: rank the 9 funds by 6-month total return, descending;
   select the top 5 (`top_n = 5`).
4. Cash filter (hurdle exactly zero — "not positive is dropped"; no
   T-bill hurdle, no moving-average hurdle, no partial scaling):
   a selected pick is a survivor if its 6-month return is strictly
   positive (`mom > 0`); it is dropped if `mom <= 0`. A pick is
   either held at its min-volatility weight or fully in cash.
5. Minimum-volatility weights (inference D2): long-only,
   fully-invested minimum-variance on the trailing-63-trading-day
   covariance of daily returns of the optimization set (see
   portfolio construction for which set). Objective: minimize
   `w'Σw` subject to `sum(w) = 1`, `0 <= w <= 1`, solved with
   scipy SLSQP (equal start `1/n`, `maxiter = 1000`,
   `ftol = 1e-12`). Weights are clipped to `[0, 1]` and
   renormalized to sum 1.
6. Fallbacks (logged, never silent): if the 63-day covariance
   contains any NaN or any non-positive diagonal variance, or if
   the optimizer fails to converge, that month falls back to equal
   weights over the optimization set and the month-end is appended
   to `fallback_months`. Validation runs recorded zero optimizer
   fallbacks in both modes.
7. Months with no signal (insufficient history or too few valid
   momenta) contribute no weight row and are dropped from the
   monthly weight frame (rows with row-sum `<= 1e-12` are removed).
   Every surviving monthly weight row is checked to sum to 1.0
   (tolerance `1e-10`); a violation raises `RuntimeError`.

## Portfolio construction

- Headline mode (`cash_mode = "transfer"`, inference D1,
  min-vol-then-transfer): compute min-volatility weights over all
  5 selected picks first, then move each dropped pick's weight to
  cash. This is the literal reading of "its share goes to cash" and
  the only reading under which the portfolio actually "moves toward
  cash when most asset classes fall together" (under
  survivors-only weighting, cash would be zero unless all five
  picks were negative). Months in which any weight lands in cash
  are recorded in `cash_months`.
- Sensitivity mode (`cash_mode = "survivors"`): compute
  min-volatility weights over the survivors only; dropped picks
  get zero and cash gets zero from the transfer (cash is nonzero
  only if there are no survivors at all).
- All-dropped month (either mode): 100% cash (BIL), recorded in
  `cash_months`.
- No leverage, no shorting, no partial cash scaling: every monthly
  row sums to exactly 1.0 across the 10 investable tickers
  (`investable = sorted(set(funds) | {cash})`).
- Cash-filter incidence (validation run): fired in 63 of 227
  month-ends; maximum cash weight 100% at the Aug 2015 month-end;
  30% at Oct 2008, 21% at Dec 2018.

## Rebalance schedule and execution timing

- Rebalance: monthly, at the month-end close. New weights apply to
  the following month.
- Execution timing — Convention A (no inner shift on B): the daily
  weight frame `B_d[t]` holds the weights decided at close `t`
  (monthly weights forward-filled to daily frequency); the
  one-day execution lag is applied by the consumer
  (`B.shift(1)` in the runner and in `main()`/tests), never
  inside the strategy. There is no `.shift()` on `B` anywhere in
  this file.
- Daily execution (`run_daily_direct`): monthly weights are
  reindexed onto the union of month-end and daily dates,
  forward-filled, reindexed to the daily panel, NaN-filled with
  0.0, and column-ordered to `investable`. Daily gross returns
  are `X_d = pct_change + 1` with the first row filled to 1.0.
  Active daily rows (row-sum `> 1e-12`) are checked to sum to
  1.0 (tolerance `1e-10`); a violation raises `RuntimeError`.

## Panel contract

- The runner hands the strategy the FULL daily panel (all 10
  tickers, untrimmed to any common valid period). The strategy
  performs its own trimming, in this order, and the runner must
  not pre-trim before `run()`:
  1. `run()` calls `strip_until_all_tickers_valid(S)`, trimming to
     the first date on which every panel ticker has a valid close
     (this is the BIL-start date in practice).
  2. `compute_valid_start_date()` then requires, per investable
     asset, at least `need = max(mom_days, vol_days) + 5 = 131`
     daily observations on the stripped panel, and sets the valid
     start to the latest across assets of the 131st observation's
     date. A missing asset or too-short series raises
     `ValueError`.
  3. Monthly weights are computed on the stripped panel; the
     equity track record starts at the valid start date.
- Consequence of this ordering: the first signal month-end is
  ~Dec 2007 (validation window starts Dec 3, 2007), not Feb 2006,
  because the 126-day momentum window is counted from the
  BIL-constrained stripped panel. Pre-trimming the panel to the
  valid start date before `run()` would be harmless to the final
  track record but would hide the warmup accounting; the declared
  contract is full-panel-in, strategy-trims-internally.

## Modes (one row per mode; modes are NEVER collapsed)

| Mode | Label | Universe | Cash | top_n | mom_days | vol_days | cash_mode | Role |
|---|---|---|---|---|---|---|---|---|
| `aaacashfilter` | AAA with cash filter (PortfoliosLab; min-vol then transfer to cash) | SPY, QQQ, IWM, IYR, EFA, EEM, GLD, DBC, TLT | BIL | 5 | 126 | 63 | transfer | Headline — the published rule as literally read (D1) |
| `aaacashfilter_survivors` | AAA cash filter, sensitivity: min-vol over survivors only | SPY, QQQ, IWM, IYR, EFA, EEM, GLD, DBC, TLT | BIL | 5 | 126 | 63 | survivors | Sensitivity only — NOT the published rule; included to show the D1 ordering matters |

Per-mode parameter tables:

### `aaacashfilter` (headline)

| Parameter | Value |
|---|---|
| `tickers` (role → ticker) | SPY → SPY, QQQ → QQQ, IWM → IWM, IYR → IYR, EFA → EFA, EEM → EEM, GLD → GLD, DBC → DBC, TLT → TLT |
| `cash` | BIL |
| `top_n` | 5 |
| `mom_days` | 126 |
| `vol_days` | 63 |
| `cash_mode` | transfer (min-vol over top 5, dropped weights → cash) |
| `funds` passed to constructor | `sorted(tickers.values())` |

### `aaacashfilter_survivors` (sensitivity)

| Parameter | Value |
|---|---|
| `tickers` (role → ticker) | SPY → SPY, QQQ → QQQ, IWM → IWM, IYR → IYR, EFA → EFA, EEM → EEM, GLD → GLD, DBC → DBC, TLT → TLT |
| `cash` | BIL |
| `top_n` | 5 |
| `mom_days` | 126 |
| `vol_days` | 63 |
| `cash_mode` | survivors (min-vol over survivors only; cash only if all 5 dropped) |
| `funds` passed to constructor | `sorted(tickers.values())` |

Both modes construct via `AAACashFilter.from_registry(mode)`, which
copies the registry entry (`MODE_REGISTRY[key].copy()`) before
reading it; unknown modes raise `ValueError`. Registry keys are
matched case-insensitively (`mode.lower()`).

## Validation (standalone, 2026-10-30; Yahoo adjusted daily closes via yfinance, Convention A execution, library compute_stats Sharpe = CAGR/vol)

| Mode | Ours | Published (PortfoliosLab page, Feb 3, 2006 → Oct 30, 2026) |
|---|---|---|
| `aaacashfilter` (headline) | 12.52% CAGR / 1.15 Sharpe / −19.68% MaxDD / 10.87% vol, Dec 3, 2007 → Oct 30, 2026 | 10.47% CAGR / −17.55% MaxDD (Mar 18, 2020; recovery 91 trading sessions); 10-yr CAGR 12.58%; YTD 17.14%; worst month May 2010 −7.7%; best month Nov 2020 +9.9% |
| `aaacashfilter_survivors` (sensitivity) | 11.90% / 0.95 / −28.58% | — (not a published rule) |

Reading the headline gap honestly: point-matching is NOT expected
and NOT achieved. CAGR is 2.05pp ABOVE published on a shorter,
later window (excludes weak early history Feb 2006 – Nov 2007,
includes the strong 2025–26 run); MaxDD is 2.13pp DEEPER but a
different episode — ours peaks Dec 30, 2008 and troughs Jul 8, 2009
(−19.68%, after a +13.73% 2008 calendar year that set the new high),
while the page's worst is Mar 2020 (−17.55%); our Mar 2020 trough
drawdown is only −12.33% (Mar 2020 month return −1.58%, cash weight
0% at both Feb and Mar 2020 month-ends — the 6-month returns of
the top picks were still positive, so the filter never fired into
the crash; min-volatility composition, not the filter, softened
March). Calendar check: our 2022 −7.87% vs published −9.31% (same
direction, close). The survivors sensitivity's materially worse
drawdown (−28.58%) supports the D1 transfer reading over
survivors-only weighting. Zero optimizer fallbacks in either mode;
monthly weights sum to 1.0 to machine precision.

## Drawdowns (see strategy docstring DRAWDOWN ANATOMY for full episodes)

- Mar 2020 — page −17.55% (peak Feb 2020 → trough Mar 18, 2020,
  recovery 91 trading sessions): monthly cadence cannot step out
  intra-month; the filter only reallocated at the March month-end,
  after the trough.
- Jul 2009 — page −13.87% (underwater Nov 2007 – Sep 2009, GFC):
  sustained multi-asset decline; the filter moved toward cash but
  survivors kept falling; ~22 months underwater.
- Dec 2018 — page −11.86% (underwater Jan 2018 – Aug 2019, rate-hike
  selloff): several picks went negative together, cash weight rose,
  but remaining equity sleeves still carried the portfolio down.
- Our-window worst (differs from the page's): Dec 30, 2008 →
  Jul 8, 2009, −19.68% (see validation table).

## Caveats (do not remove)

- Labeled reconstruction, not a verified replication: D1
  (min-vol-then-transfer ordering), D2 (63-day daily-return
  covariance; no estimator/shrinkage stated on the page), D3 (BIL
  for ^CASHX), D4 (126 trading days for "6 months") are inferences.
  If PortfoliosLab ever states its min-volatility estimator or its
  cash-filter ordering explicitly, D1/D2 must be replaced with the
  stated rule, not patched around.
- The filter protects against grinding joint declines, not flash
  crashes — expect the worst drawdown to still be a crash month.
  V-recoveries impose a whipsaw tax: sleeves dropped to cash at a
  month-end trough miss the first month of the rebound.
- Joint stock-bond drawdowns concentrate the portfolio into
  whatever is still rising (gold/commodities) — a concentrated bet,
  not diversification. Check cash weight AND survivor count, not
  just the headline allocation.
- Full-library run context: the Oct 31, 2026 post-split
  full-library run (data_as_of 2026-10-30,
  `data/final_summary_report.csv`, RUN COMPLETENESS 1683 ran /
  0 omitted / 25 quarantined) predates this promotion, so this
  strategy's mode rows first appear in the NEXT full-library run;
  until then the figures above are the standalone validation.
