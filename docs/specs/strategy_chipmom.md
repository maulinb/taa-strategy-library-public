# strategy_chipmom — AlphaPilot Chip Momentum Rotation (2026)

Builder-grade implementation spec. Source of truth for the code:
`strategy_chipmom.py` (root). Sandbox original (record):
`research/sandbox/sandbox_strategy_chipmom.py`.

## 1. Source

- **Site / author:** AlphaPilot (user-contributed playbook),
  "Chip Momentum Rotation: +428% Backtest on 10 Semiconductor
  Perps", published October 30, 2026.
- **URL:** https://www.alphapilot.tech/playbooks/chip-momentum-rotation-428-backtest-on-10-semiconductor-perps-ac308b
- **Replication status:** PRACTITIONER RULE REPLICATION (PARTIAL)
  of a practitioner playbook page (no paper). The page's five
  steps are fully specified; validation: rule CONFIRMED on every
  headline figure on the overlapping window (total/CAGR/Sharpe/
  exposure within 1pp) with two KNOWN DISCREPANCIES (D7 page
  endpoint artifact, D8 MaxDD gap — see §9). Captured source in
  the repo: `docs/literature/web/alphapilot-chip-momentum-rotation/`
  (`source.md` claims ledger + `page-text.md` full page copy +
  `paper-page.pdf` full-page PDF).
- **Author's own caveats (they carry into this spec):** the page
  trades USDC-margined perpetual contracts, not the underlying
  stocks; its backtest charges 0.03% per trade and reports zero
  funding cost. Most of the gain came in 2026 (by end-2025 the
  account was up only ~112%); four months ran +25% to +44%.
  Single-sector concentration: 10 semiconductor names, top 4 held.
- **Promotion:** Nov 22, 2026, branch `promote/chipmom-20261122`,
  from the Nov 22 sandbox build at Maulin's direction ("Seems
  like one is ready to promote"). Promotion changes were plumbing
  only (AlgoResult return per the runner contract, DATA_SOURCES +
  SELF_LOADING declarations, `mag7breadth_extra_daily.csv` via
  ensure_cache with a registered builder); no rule, threshold,
  universe, rebalance, or data change. Standalone figures
  bit-identical after promotion (§9).

## 2. Modes

| Mode | Meaning |
|---|---|
| `chipmom` | The author's rule exactly as published (gross of costs; the page's 0.03%/trade is a diagnostic only, not a mode). |

Registry: `CHIPMOM_MODE_REGISTRY` in `strategy_chipmom.py`,
aliased as `MODE_REGISTRY`. One mode, one row — modes are never
collapsed.

### Per-mode parameters — `chipmom`

| Parameter | Value |
|---|---|
| top_n | 4 (hold the top four positive-momentum chips) |
| slot | 25% per pick; empty slots stay in cash |
| skip | 5 trading days (skip the most recent week) |
| lookback | 125 trading days (see §5 — the implemented momentum is P(t−5)/P(t−130); the page-literal 120 is a documented KNOWN DISCREPANCY, §9) |
| cost | 0.0 (gross, 0 bps; page charges 0.03%/trade) |
| start | 2022-01-03 (first Monday Jan 2022; published backtest start) |
| rebalance | Weekly — first trading day of each ISO week (D3) |
| tickers.NVDA | NVDA |
| tickers.AMD | AMD |
| tickers.TSM | TSM |
| tickers.MU | MU |
| tickers.INTC | INTC |
| tickers.AVGO | AVGO |
| tickers.AMAT | AMAT |
| tickers.ASML | ASML |
| tickers.MRVL | MRVL |
| tickers.QCOM | QCOM |

## 3. Universe and ticker roles

Fixed 10-ticker universe (per-mode `tickers` dict in the registry;
per-algorithm ticker-role convention — each chip is its own role).
All ten are held at most 25% each; at most four held at once; the
rest of the account is cash (a zero-yield placeholder in the
weights — cash earns nothing in this strategy, matching the page,
which reports no funding/cash yield). All ten are real stocks with
history back to at least 2019 (TSM/ASML/BABA extra file starts
2019-01-02; the S&P 500 panel starts 1995). The binding start is
the published window, Jan 2022.

## 4. Data

- Prices: daily adjusted closes. 8 chips (NVDA/AMD/MU/INTC/AVGO/
  AMAT/MRVL/QCOM) from `data/sp500_prices.parquet` via
  `ensure_cache` (registered builder `pull_sp500_prices.py`);
  TSM/ASML from `data/mag7breadth_extra_daily.csv` via
  `ensure_cache` (registered builder
  `data/pull_mag7breadth_extra.py`, yfinance, 2019-01-02 ->).
  The extra file is a registered cache: a missing file is rebuilt
  by its builder, or fails loudly under `TAA_OFFLINE=1` naming
  the manual step — never silently degraded.
- Panel: the two sources are inner-joined on the common
  trading-day index and `dropna(how="any")` — the panel ends
  2026-10-09, the S&P 500 panel's last date (D2). The extra
  file runs to 2026-11-20 but its tail beyond Oct 9 never
  enters the backtest.
- The runner panel (`data/taa_prices.csv`) does NOT carry TSM/
  ASML, so the strategy is `SELF_LOADING`: it ignores the
  runner's panel and self-loads (same pattern as
  `strategy_vermeulen.py`). Declared in `DATA_SOURCES` as
  `yahoo: [10 chips]`; `parquet: ["sp500_prices.parquet"]`;
  `csv: ["mag7breadth_extra_daily.csv"]`; `fmp: []`; `fred: []`.

## 5. Signal pipeline (per rebalance date t, closes only)

All indicators use data through close t only (no lookahead).
Weights `B[t]` decided at the close of day t earn the return of
day t+1 via the runner's `B.shift(1)` convention — i.e. trading
AT the close of the rebalance day, next-close execution
(Convention A, #102). The page does not state its execution lag;
"Repeat next Monday" suggests the Monday close is the trade
point, which would flatter results by one day per rebalance —
the same-day diagnostic is reported in §9 (D4).

1. **Rebalance dates:** first trading day of each ISO week
   (Monday, or Tuesday when Monday is a holiday — D3). The
   first rebalance needs a full 125-day lookback + 5-day skip
   (130 sessions of history).
2. **Momentum:** `mom[i] = P_i(t−5)/P_i(t−5−125) − 1` for each
   of the 10 chips — a six-month return skipping the most recent
   week (D6: 125 and 5 are TRADING days, as the page states).
   NOTE the index arithmetic: the base price is t−130, not t−125.
   The page's formula as written, P(t−5)/P(t−125), is the
   page-literal LOOKBACK=120; the promoted configuration keeps
   the validated LOOKBACK=125 (see §9 — switching to 120 closes
   April 2022 but overshoots the published total by 40pp, so 125
   is the validated configuration and 120 is documented as a
   known discrepancy, not adopted).
3. **Positive filter:** drop any chip with a zero or negative
   score. The filter is essential (removing it gives −56.29%
   MaxDD); it is the risk control that lets the book go to cash
   when the whole group turns down.
4. **Ranking:** rank the survivors by momentum (stable sort,
   ties keep panel order) and keep the top four.
5. **Sizing:** each pick gets exactly 25% of the account;
   empty slots stay in cash. Long only, 1x leverage, no
   volatility sizing, no ranking tilt.
6. **Between rebalances:** weights are held constant (forward-
   filled daily); no trading between Mondays.
7. **Validity / warmup:** no weights are emitted before the
   first valid rebalance (130 sessions after panel start) — no
   zero-filling through the warmup. The equity curve starts
   2019-07-15 on full history; the published window starts
   2022-01-03.

## 6. Accounting

- `X` = daily price relatives per chip (`pct_change + 1`,
  NaN → 1.0); portfolio return `Σ_i B_{i,t−1} (X_{i,t} − 1)`.
- Gross of costs in the headline run (COST = 0.0). Cost
  diagnostic: 0.03%/trade (the page's charge) moves MaxDD
  −42.04% → −42.10% and costs 1.16% of capital over the whole
  backtest vs the page's 2.2% — costs are NOT the cause of the
  MaxDD gap (§9).
- Equity = cumprod(1 + daily return). Sharpe = mean/std of daily
  returns × √252. CAGR uses n/252 years in the standalone smoke
  test; the runner annualizes by calendar years — the convention
  spread is ≤0.15pp on this window (see §9).

## 7. Panel contract / warmup

- `SELF_LOADING = True`: `run()` ignores the runner's panel
  argument and self-loads (see §4). The default
  `prepare_panel` trim of the runner's panel is therefore
  irrelevant to the computation, but the runner still requires
  the sliced panel to have ≥120 rows — `data/taa_prices.csv`
  daily has ~7,000, so the check passes.
- No weights are emitted before the first valid rebalance
  (§5 step 7). Zero-weight rows after the start are real
  decisions (cash filter), not warmup filler.
- The strategy's own panel drops any row with a NaN chip
  (`dropna(how="any")` after the inner join), so the panel is
  the intersection of all ten names' validity.

## 8. Runner encoding

None — the mode returns the real `B`/`X` (10 columns, one per
chip) in an `AlgoResult`. The runner recomputes returns as
`(B.shift(1)·(X−1)).sum(1)` and reproduces the standalone
equity on the same panel exactly (runner-contract check,
Nov 22, 2026, in-memory harness: max |runner-equity −
AlgoResult.equity| = 0.0; `B` 1821×10, `X` 1821×10, no NaN;
fee 0.0). No synthetic encoding, no cost term, no placeholder
result. Promotion changed the return type from the sandbox's
bespoke `ChipMomResults` dataclass (which carried pre-shifted
weights) to `AlgoResult` with unshifted decision weights —
returning pre-shifted weights would double-lag under the
runner's own shift. The full runner trial is in §9.

## 9. Validation

Published (AlphaPilot playbook, Jan 2022 → Oct 28, 2026,
0.03% cost): total +428.5%, CAGR 41.2%/yr, Sharpe 1.02,
MaxDD −45.4% vs benchmark +325%; avg exposure 84.7%; fully in
cash Jul–Oct 2022; best month Apr 2026 +43.6%, worst Jul 2026
−29.9%; 438 trades costing 2.2% of capital.

**Standalone (repo panels, next-close, gross, Jan 2022 →
2026-10-09):**

| | Total | CAGR | Sharpe | MaxDD | Avg exposure |
|---|---|---|---|---|---|
| Ours | +427.9% | 41.95% (41.80% cal-yr) | 1.04 | −42.04% | 84.8% |
| Published | +428.5% | 41.2%/yr | 1.02 | −45.4% | 84.7% |

Yearly (published window): 2023 +104.2%, 2024 +57.7%,
2025 +1.5%, 2026 +172.7% (to Oct 9). Full history
(2019-07-15 → 2026-10-09): 49.11% / 1.17 / −43.25%.
Same-day execution (page convention): +415.3% / 41.22% /
1.02 / −42.26% (was +421.4% / 41.57% / 1.03 in the sandbox:
the diagnostic now applies unshifted decision weights
directly, including the final day; headline next-close
figures are unaffected). Fresh Yahoo closes reproduce the repo
panel EXACTLY to Oct 9 (+427.9%), then fall to +393.1% by
Oct 28 on the real Oct 12–16 chip selloff (see D7).

**KNOWN DISCREPANCY D7 — page endpoint artifact (page-side,
open):** the published total (+428.5%) equals OUR total at
Oct 9 (+427.9%), not at Oct 28 (+393.1% on fresh Yahoo
closes). The Oct 12–16 selloff is a real market move (all 10
chips down, QQQ −5.5% that week; held names AMD/MU/INTC/MRVL
fell −13% to −17% Oct 9→16) and every chip's six-month
momentum was hugely positive on Oct 5 (+119% to +228% for the
held names), so no variant of the stated rule could have been
in cash that week. The page's backtest data effectively ends
~Oct 9 despite the stated Oct 28 end, or its headline numbers
were frozen before the selloff. The rule itself reproduces
exactly on the overlapping window — this is a page endpoint
artifact, not a rule mismatch. Not chased further.

**KNOWN DISCREPANCY D8 — MaxDD −42.04% vs published −45.41%
(NOT closed):** CAGR/Sharpe/total/exposure all match to <1pp,
so the engine is right and the gap sits in the 2022 drawdown
trough (ours −42.0% Jan 2022→Jun 2023 vs published −45.4%
"mostly in the 2022 chip bear market"). Gap concentrated in
Jan 2022 (ours −17.8% vs page −19.7%; Apr −16.4% vs −17.1%);
cash Jul–Oct 2022 confirmed at 0.0% exposure. Gap-closing
tried (round 1, 2026-11-22): 0.03%/trade cost → −42.10%;
redistribute empty slots 100% among passing names → −46.79%
(overshoots published by 1.4pp AND overshoots total +456% vs
+428% — not the page's rule); no positive filter → −56.29%
(filter confirmed essential). Round 2 (2026-11-22): the page's
formula P(t−5)/P(t−125) makes LOOKBACK=120 the page-literal
formula — lookback 120 → +468.9% / 44.20% / 1.07 / −46.07%
(April 2022 CLOSED at −17.0% vs page −17.1%, but total
overshoots +428.5% by 40pp and MaxDD overshoots −45.41% by
0.66pp); lookback 130 → +495.1% / 45.57% / −42.20%.
Unadjusted closes (perp-like, no dividends) to Oct 28 →
+357.9% / 37.28% / 0.96 / −44.75% (MaxDD 0.66pp off, but
total 70pp BELOW the page — dividends cannot be the page's
convention, since the page's total matches the
dividend-inclusive run; Jan/Apr 2022 monthlies identical
adjusted vs unadjusted). Unadjusted + lookback 120 →
+443.6% / 42.28% / 1.04 / −45.05% (closest on MaxDD, 0.36pp
off, but total 15pp high). Friday scoring → +365.9% /
−42.57% (to Oct 28); Monday-open execution → +132.4% /
0.53 (ruled out). Universe: all 10 names traded every day
Jan–Apr 2022. Benchmark: equal-weight 10-chip B&H +361.4%
to Oct 9 (~+334% to Oct 28) vs page +325%. Trade count: ours
198 25%-slot trades (implied cost 1.48%) vs page 438 trades
(2.2%) — a secondary discrepancy; the page's engine turns
over ~2.2x more, which no lookback explains. January 2022
(−17.8% vs −19.7%) is unexplained by EVERY variant —
most likely perp-vs-stock prints in the January selloff or a
holdings difference on one January Monday. NOT closed.
Evidence needed: the page's trade log, or perp price data
for Jan 2022. The promoted configuration keeps the validated
LOOKBACK=125; switching to 120 would trade one closed month
for a 40pp total overshoot and is NOT adopted.

**Runner trial (Nov 22, 2026, `run_all_strategies.py --strategy
strategy_chipmom --speed-run --no-plots`, TAA_OFFLINE=1,
TAA_FMP_FALLBACK=0, worktree `promote/chipmom-20261122`;
`data/final_summary_report.strategy_chipmom.csv`):**

| | CAGR | Sharpe | MaxDD | Window |
|---|---|---|---|---|
| Runner `chipmom` | +49.02% | +1.19 | −43.25% | 2019-07-15 → 2026-10-09 |
| Standalone full history | +49.11% | +1.17 | −43.25% | 2019-07-15 → 2026-10-09 |

`OK ChipMom [chipmom] CAGR=49.02% Sharpe=1.19`. 1 mode
planned, 0 omitted, 0 warnings, 2 runs (SPY Buy & Hold
10.42%/0.57/−55.19% alongside). Vol 41.36%, MaxMonthlyDD
−39.48%, WorstMonth −29.92% (the page's worst month, Jul 2026
−29.9%, reproduced), YTD +155.97%, 1YR +205.94%, current
AMD/MU/INTC/MRVL 25% each. `Missing_Tickers: ASML TSM` on the
runner row is the runner panel only — the strategy self-loads
both from `mag7breadth_extra_daily.csv` (see §4). The runner
row is flagged STALE (equity ends 2026-10-09, 30 sessions
behind the Nov 20 reference) — expected: the strategy's own
panel ends Oct 9 (D2), not a trial failure.

**Runner-vs-standalone (the proof):** the runner curve sliced
to the published window reproduces the standalone figures
EXACTLY — +427.9% total / 41.80% CAGR (calendar years) /
Sharpe 1.04 / MaxDD −42.04%. The full-history spread
(49.02% vs 49.11% CAGR, 1.19 vs 1.17 Sharpe) is the
annualization convention only (calendar years vs n/252;
Sharpe = CAGR/vol in the runner). MaxDD is identical on
both windows. No panel-handling spread: the strategy
self-loads, so the runner's holiday-row ffill never touches
its panel.

## 10. Drawdown anatomy (observed, published window Jan 2022 → Oct 9, 2026)

- **2022-01-04 → 2023-06-09 (−42.0%, worst):** the slow
  six-month window kept the strategy invested into the chip
  bear market (Jan 2022 −17.8% ours / −19.7% page, Apr 2022
  −16.4% / −17.1%), then the cash filter kept it out
  Jul–Oct 2022; recovery took until mid-2023. [observed]
- **2025-01-24 → 2026-01-05 (−41.4%):** the early-2025
  slide (page: ~−29% Feb–Apr 2025) plus the choppy second
  half of 2025. [observed]
- **2026-06-23 → 2026-10-09 (−37.8%, still open at panel
  end):** the Jul 2026 −29.9% month plus the Oct 2026 chop;
  the Oct 12–16 selloff deepened it further on fresh closes
  (see D7). Fresh Yahoo to Nov 20, 2026: chips crashed a
  further 30–55% Oct 9 → Nov 20 (INTC −51%, MRVL −55.6%,
  NVDA −45.3%) while the rule held AMD/MU/INTC/MRVL — the
  page's numbers end Oct 28 and do not contain this leg.
  [observed]
- **Published (page):** worst months Jan 2022 (−19.7%) and
  Apr 2022 (−17.1%), Jul 2026 (−29.9%, single worst month),
  Feb–Apr 2025 (~−29%). The strategy's risk is concentrated
  in slow-window entries into sector bear markets and in
  top-4 concentration: one bad month in the held names is a
  portfolio-level event. [observed, published]

## 11. Maintenance

Modifying this strategy's logic, thresholds, universe, rebalance
cadence, cost handling or data sources MUST update, in the same
change: this spec (§§2–8), the file's 7-section docstring, and
the paper-map row's `results_comparison` if the validation story
changes. Stale docs are worse than no docs — mark "needs review"
rather than leaving wrong numbers. The runner trial figures live
in §9; if a later run moves them, update §9, the docstring's
WHERE TO FIND RESULTS, and the paper-map row together.
