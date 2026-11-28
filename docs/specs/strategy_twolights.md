# strategy_twolights — Tactfolio Two Lights v3 (2026)

Builder-grade implementation spec. Source of truth for the code:
`strategy_twolights.py` (root). Sandbox original (record):
`research/sandbox/sandbox_strategy_twolights.py`.

## 1. Source

- **Site / author:** Tactfolio, "Two Lights" (v3), published
  November 11, 2026.
- **URL:** https://tactfolio.com/s/tactfolio/two-lights
- **Replication status:** PRACTITIONER RULE REPLICATION (PARTIAL)
  of a practitioner page (no paper; the version's exact rules
  are Plus/Pro paywalled, but the public summary states every
  threshold plus two validation windows). Validation: rule
  CONFIRMED on returns and benchmarks on the overlapping window
  (CAGR within 1pp on both windows, benchmarks match) with one
  KNOWN DISCREPANCY (D8 MaxDD gap — see §9). Captured source in
  the repo: `docs/literature/web/tactfolio-two-lights/`
  (`source.md` claims ledger + `page-text.md` full page copy +
  `paper-page.pdf` full-page PDF).
- **Author's own caveats (they carry into this spec):** "It uses
  no interest-rate data, so a rate-driven bear market like 2022
  can still hurt it." "The rules were chosen on the same history
  they are tested on, so the backtest flatters it."
  (In-sample selection is the standing caveat.)
- **Promotion:** Nov 22, 2026, branch `promote/twolights-20261122`,
  from the Nov 22 sandbox build at Maulin's direction ("Let's do
  268 and two lights"). Promotion changes were plumbing only
  (AlgoResult return per the runner contract, DATA_SOURCES +
  SELF_LOADING declarations, `taa_prices.csv` via ensure_cache
  with a registered builder); no rule, threshold, universe,
  rebalance, or data change. Standalone figures bit-identical
  after promotion (§9).

## 2. Modes

| Mode | Meaning |
|---|---|
| `twolights` | The author's rule exactly as published, vol/crash computed on QQQ (primary, as published). |
| `twolights_ndx` | Same rule with vol/crash computed on the ^NDX index instead of QQQ (sensitivity for the D1 proxy choice). |

Registry: `TWOLIGHTS_MODE_REGISTRY` in `strategy_twolights.py`,
aliased as `MODE_REGISTRY`. Two modes, two rows — modes are
never collapsed.

### Per-mode parameters — `twolights` (primary)

| Parameter | Value |
|---|---|
| vol window | 21 sessions (D5) |
| vol max | 0.28 (21d vol must be below 28%/yr for the calm light) |
| ratio window | 126 sessions (D6) |
| crash std window | 63 sessions (D2) |
| crash sigma | 2.0 (crash day = return worse than −2 SD) |
| crash memory | 21 sessions (D3) |
| cost | 0.0 (gross, 0 bps; page cost rows: 20bps → 40.09%/yr) |
| start | 2010-02-01 (published backtest start) |
| since-2016 | 2016-01-01 (second published window) |
| rebalance | Daily — signals computed at every close |
| tickers.signal | QQQ |
| tickers.levered | TQQQ |
| tickers.mid | QLD |
| tickers.cash | BIL |
| tickers.chip | SMH |
| tickers.benchmark | SPY |

### Per-mode parameters — `twolights_ndx` (sensitivity)

Identical to `twolights` except `tickers.signal` = NDX: the vol
and crash legs are computed on the ^NDX index series instead of
the QQQ ETF. The ratio leg is SMH/QQQ in both modes (D6), and
the holdings (TQQQ/QLD/BIL) are the same. This mode exists to
test the D1 proxy choice, not as a separate rule — it is worse
on every figure (40.25% / 1.06 / −52.44% vs 45.66% / 1.16 /
−51.52%), so QQQ is the better proxy (D1 resolved).

## 3. Universe and ticker roles

Fixed 7-ticker universe (per-mode `tickers` dict in the registry;
per-algorithm ticker-role convention — Algo logic reads tickers
from `self.config["tickers"]`, never from literals). Roles:
`signal` (the index/ETF the vol and crash legs are computed on),
`levered` (TQQQ, the 3x gear), `mid` (QLD, the 2x gear), `cash`
(BIL, the 0x gear — BIL adjusted close grows with the T-bill
yield, so the cash leg earns yield), `chip` (SMH, the ratio
numerator), `benchmark` (SPY, used only by the `__main__`
smoke diagnostic, not by the rule). At most one gear is held at
a time; the book is always 100% in exactly one of TQQQ/QLD/BIL.
The binding start is the published window, Feb 2010; the panel
(QQQ) starts 1999-03-10 and the full-history equity starts
1999-09-07 (126th session).

## 4. Data

- Prices: daily adjusted closes from `data/taa_prices.csv` via
  `ensure_cache` (registered builder `pull_taa_prices.py`,
  1980-01-02 → 2026-11-20). The panel is a registered cache: a
  missing file is rebuilt by its builder, or fails loudly under
  `TAA_OFFLINE=1` naming the manual step — never silently
  degraded. No other data file is needed: this strategy has NO
  dependency on any gitignored/unregistered file (the
  promotion-blocker class found on Chip — an unregistered extra
  file — does not apply here; verified in the promotion package).
- Panel: rows are kept where QQQ trades (`QQQ.notna()`); the
  panel is a union grid with NaN rows on days some tickers do
  not trade. Index is normalized to `datetime64[ns]`
  (datetime-resolution convention).
- The strategy is `SELF_LOADING`: it ignores the runner's panel
  and self-loads (same pattern as `strategy_vermeulen.py`).
  Declared in `DATA_SOURCES` as `yahoo: [QQQ, TQQQ, QLD, BIL,
  SMH, SPY, NDX]`; `parquet: []`; `csv: ["taa_prices.csv"]`;
  `fmp: []`; `fred: []`.

## 5. Signal pipeline (per decision date t, closes only)

All indicators use data through close t only (no lookahead).
Weights `B[t]` decided at the close of day t earn the return of
day t+1 via the runner's `B.shift(1)` convention — i.e. trading
AT the close, next-close execution (Convention A, #102). The
page says signals and trades happen at the daily close
(same-day); the same-day diagnostic overshoots the published
figures wildly (63.52%/yr), confirming the page does NOT credit
the signal day's return — next-close is the right validation
(D4 resolved, §9).

1. **Signal series:** `sig` = QQQ (`twolights`) or ^NDX
   (`twolights_ndx`) adjusted closes; `logret = log(sig /
   sig.shift(1))`.
2. **Light 1 (calm):** 21-day vol = std of daily log returns
   over the trailing 21 sessions (including t), annualised by
   √252, ddof=1 (D5). Green iff vol21 < 0.28.
3. **Light 2 (chip leadership):** ratio = SMH/QQQ; green iff
   ratio > its trailing 126-session mean including today (D6).
4. **Crash day:** return worse than −2 × std of daily log
   returns over the previous 63 sessions excluding t, ddof=1
   (D2). Crash memory = any crash day in the trailing 21
   sessions including today (D3).
5. **Gear (three rungs):** both lights green → TQQQ (3x).
   Either light red and no crash in memory → QLD (2x). Either
   light red and crash in memory → BIL (0x). The red leg is
   never touched by any demotion variant (see §9 — the a2b
   step-down demotes only the green leg).
6. **Validity / warmup:** no weights are emitted before the
   126th session (the binding constraint is the 126-session
   ratio MA; vol needs 21, crash memory 64+20=84). NOTE:
   boolean comparisons never yield NaN, so
   `first_valid_index()` on the boolean lights is useless — the
   code uses explicit row counts (the warmup bug found and fixed
   during the sandbox build: the first version emitted weights
   ~5 months before the ratio MA was computable). No
   zero-filling through the warmup.

## 6. Accounting

- `X` = daily price relatives per holding (`pct_change + 1`,
  NaN → 1.0); portfolio return `Σ_i B_{i,t−1} (X_{i,t} − 1)`.
- Gross of costs in the headline run (COST = 0.0). Cost
  diagnostic from the page's table: 20bps → 40.09%/yr, 40bps →
  31.83%/yr. Costs are NOT negligible for a daily-switching
  3x/2x strategy, but they do not explain the MaxDD gap (§9).
- Equity = cumprod(1 + daily return). Sharpe = mean/std of daily
  returns × √252. CAGR uses n/252 years in the standalone smoke
  test; the runner annualizes by calendar years — the convention
  spread is ≤0.15pp on the published window (see §9).

## 7. Panel contract / warmup

- `SELF_LOADING = True`: `run()` ignores the runner's panel
  argument and self-loads (see §4). The default
  `prepare_panel` trim of the runner's panel is therefore
  irrelevant to the computation, but the runner still requires
  the sliced panel to have ≥120 rows — `data/taa_prices.csv`
  daily has ~7,000, so the check passes.
- No weights are emitted before the 126th session (§5 step 6).
  Zero-weight rows after the start are real decisions (a gear
  the book is not in), not warmup filler.
- The strategy's own panel is filtered to days QQQ trades; the
  ratio leg needs SMH and QQQ on the same days, and the
  holdings (TQQQ/QLD/BIL) all trade on QQQ days.

## 8. Runner encoding

None — the mode returns the real `B`/`X` (3 columns, one per
holding) in an `AlgoResult`. The runner recomputes returns as
`(B.shift(1)·(X−1)).sum(1)` and reproduces the standalone
equity on the same panel exactly (runner-contract check,
Nov 22, 2026, in-memory harness: max |runner-equity −
AlgoResult.equity| = 0.0 for both modes; `B` 6827×3, `X`
6827×3, no NaN; fee 0.0). No synthetic encoding, no cost term,
no placeholder result. Promotion changed the return type from
the sandbox's bespoke `TwoLightsResults` dataclass (which
carried pre-shifted weights) to `AlgoResult` with unshifted
decision weights — returning pre-shifted weights would
double-lag under the runner's own shift. The full runner trial
is in §9.

## 9. Validation

Published (Tactfolio Two Lights v3, Feb 2010 → Nov 2026):
46.7%/yr, worst −45%; since 2016: 55.5%/yr, worst −44.7%;
SPY 14.3%/−34%, TQQQ 39.9%/−82%; $1 → ~$77 over 10y vs $4
SPY, $24 TQQQ. The page's backtest table (recovered from its
public API, D10): total +61,118%, CAGR 46.61%, Vol 39.25%,
MaxDD −44.71%, Sharpe 1.17; next-day-open reality check
43.45% / −48.00%; costs 20bps → 40.09%, 40bps → 31.83%;
current drawdown −13.88%.

**Standalone (repo panel, next-close, gross, Feb 2010 →
2026-11-20):**

| | Total | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| Ours `twolights` | +54,972% | 45.66% (45.60% cal-yr) | 1.16 | −51.52% |
| Published | +61,118% | 46.61%/yr | 1.17 | −44.71% |
| Ours `twolights_ndx` | +29,082% | 40.25% (40.20% cal-yr) | 1.06 | −52.44% |

Since-2016: ours 54.54% / 1.25 / −51.52% vs published
55.5%/yr, worst −44.7% ($1 → $71.4 over Nov 2016–Nov 11 vs
page ~$77). SPY same window 13.60%/0.83/−33.72% vs published
14.3%/−34%; TQQQ B&H 40.40%/−81.7% to Nov 11 vs published
39.9%/−82%. Gear shares 3x 41.2% / 2x 29.6% / 0x 29.2%; avg
daily turnover 0.120. Full history (1999-09-07 →
2026-11-20): `twolights` 27.70% / 0.90 / −51.52%;
`twolights_ndx` 24.61% / 0.83 / −52.44%. Same-day execution
diagnostic: 63.52% / 1.48 / −49.00% (overshoots published by
17pp — D4 resolved: next-close is the right validation).

**KNOWN DISCREPANCY D8 — MaxDD −51.52% vs published −44.71%
(NOT closed):** CAGR/Sharpe/total match to <1pp and both
benchmarks match, so the engine is right and the gap sits in
the 2022 drawdown. Gap-closing tried in three rounds
(2026-11-22, report research_2026-11-22.md Validation
addendum; round-3 detail hidden_files/round3_twolights.md):
round 1 — EVERY threshold sensitivity makes MaxDD WORSE
(crash σ 1.5 → −59.01%, 2.5 → −56.44%; crash std window 21 →
−51.09%; crash memory 10 → −69.78%, 30 → −58.45%; vol max
25% → −59.44%, 30% → −55.90% with CAGR 46.78% matching;
ratio MA 100d → −54.94%, 150d → −52.18%; red→BIL → −51.70%
but CAGR collapses to 35.66%). Conventions checked: weekly
MaxDD −51.41%, monthly −50.99%, worst calendar year −39.5%,
worst rolling 12m −46.10% — none is −45%. Round 2 — the
published point (46.61%, −44.71%) lies above the frontier
every tested rule traces: grind-exits (red-streak N=5/10/20 →
−53.30%/−51.10%/−50.50%, CAGR 36.7–37.8%), crash lockouts
(N=1/2/3/5/21 → −53.22% to −43.18%, CAGR 39.45%→26.69%),
crash step-down to QLD (N=2 → −46.70%/44.48%, closest),
vol hysteresis → −53.55%, ratio margin +1% → −53.73%,
definition variants → −51.10% to −53.14%. The two days that
build the gap are 2022-01-05 and 2022-01-21 — crash days
that fired while BOTH lights were green, so crash memory
never bound; flipping exactly one to BIL reproduces the page
almost exactly (Jan 5: 46.50% / 1.17 / −46.61% / +60,551%
vs page 46.61% / 1.17 / −44.71% / +61,118%). Round 3 — crash
→ step DOWN ONE GEAR (red leg untouched): demote while 21d
crash memory active → 40.00% / −45.18%; demote on the crash
day itself → 43.94% / −51.64%; **demote on the day AFTER a
crash day (a2b) → 45.64% / 1.17 / −46.58% / +54,887% —
closest joint reproduction in rounds 1–3 (Sharpe exact,
since-2016 55.98% vs page 55.5%)**; demote while green-crash
memory active → 40.25% / −46.62%. Step-down frontier
t+1..t+2 → 44.89% / −44.83% (MaxDD 0.12pp off, CAGR 1.72pp
low). NOT closed — the published point still lies above every
tested frontier.

**TESTED, NOT ADOPTED — day-after-crash step-down (a2b):**
45.64% / 1.17 / −46.58% is the closest joint reproduction of
both published figures, but it is NOT adopted as canonical: it
deviates from the published summary rule (21-session BIL
memory) to fit the vendor's numbers, and the standing rule is
never to tune invented parameters to force-match a vendor
backtest. The monthly table (D10, below) now shows its
January (−19.99%) contradicts the page's own January
(−25.65%), so its headline closeness is coincidental on the
wrong mechanism. Documented here, in the docstring (D8/D10),
and in the paper-map row — not in the code path. No a2b
kwargs were added; defaults unchanged.

**D10 — monthly table (recovered 2026-11-22, promotion
package):** the page is a JS SPA; its public API
(`/api/public/results/<strategyId>?revision=…`) returns the
full daily equity series (4,221 sessions, 2010-02-11 →
2026-11-20; headline re-confirmed from the API). Monthlies
computed from that series vs base / corrected-a2b:

| Month | Page | Base | a2b |
|---|---|---|---|
| Sep 2021 | −11.81% | −15.16% | −15.16% |
| Oct 2021 | −0.01% | −0.01% | −0.01% |
| Jan 2022 | **−25.65%** | **−25.65%** | −19.99% |
| Feb 2022 | +1.80% | +1.90% | +1.90% |
| Mar 2022 | **+23.47%** | **+0.05%** | +0.05% |
| Apr 2022 | −26.10% | −25.60% | −25.60% |
| Jun 2022 | +3.91% | +0.08% | +0.08% |
| Jul 2022 | +29.39% | +24.71% | +24.71% |
| Dec 2022 | −24.44% | −24.22% | −24.22% |

The round-2 Jan 2022 −27.7% figure is
settled by the page's own series: −25.65%, matching our
recomputation. API payload saved in the research record
(hidden_files/twolights_page_results_api_2026-11-22.json);
comparison script hidden_files/round3_scripts/
twolights_monthly_compare.py.

Reading: **the January mechanism is refuted.** The page's
book was 3x through the whole January selloff, exactly like
base — any variant that avoids a January crash day (a2b,
single-day-BIL flips) produces a January monthly the page
does not have. The gap is built AFTER January: the page's
drawdown trough is 2022-01-27 and it recovers through Mar
(+23.47%) and Jun (+3.91%) while base sits in BIL (crash
memory + red lights); base's trough is 2022-05-03. The
missing detail is therefore a re-entry/timing difference in
Feb–Mar 2022 (the book back in gear while the summary rule's
21-session crash memory still binds), NOT a January exit.
The canonical call stands: promote the summary-literal config.

**Runner trial (Nov 22, 2026, `run_all_strategies.py --strategy
strategy_twolights --speed-run --no-plots`, TAA_OFFLINE=1,
TAA_FMP_FALLBACK=0, worktree `promote/twolights-20261122`;
`data/final_summary_report.strategy_twolights.csv`):**

| | CAGR | Sharpe | MaxDD | Window |
|---|---|---|---|---|
| Runner `twolights` | +27.65% | +0.82 | −51.52% | 1999-09-07 → 2026-11-20 |
| Runner `twolights_ndx` | +24.57% | +0.74 | −52.44% | 1999-09-07 → 2026-11-20 |
| Standalone full history `twolights` | +27.70% | +0.90 | −51.52% | 1999-09-07 → 2026-11-20 |
| Standalone full history `twolights_ndx` | +24.61% | +0.83 | −52.44% | 1999-09-07 → 2026-11-20 |

`OK TwoLights [twolights] CAGR=27.65% Sharpe=0.82` and `OK
TwoLights [twolights_ndx] CAGR=24.57% Sharpe=0.74`. 2 modes
planned, 0 omitted, 0 warnings, 3 runs (SPY Buy & Hold
10.42%/0.57/−55.19% alongside). Runner rows: twolights Vol
33.61%, MaxMonthlyDD −50.99%, WorstMonth −25.65% (Jan 2022,
reproduced), YTD +55.91%, 1YR +75.99%, current BIL 100%;
twolights_ndx Vol 33.41%, WorstMonth −25.65%, YTD −9.28%,
1YR −1.24%, current QLD 100%. `Missing_Tickers` empty on both
rows; 0 warnings logged. No panel-handling spread: the
strategy self-loads, so the runner's holiday-row ffill never
touches its panel. The runner rows are flagged STALE (equity
ends 2026-11-20, the Nov 20 reference) — expected: the
strategy's own panel ends Nov 20, not a trial failure.

**Runner-vs-standalone (the proof):** the runner curve sliced
to the published window reproduces the standalone figures
EXACTLY — `twolights` +54,972% total / 45.66% CAGR (n/252;
45.60% calendar years) / Sharpe 1.16 / MaxDD −51.52%;
`twolights_ndx` +29,082% / 40.25% / 1.06 / −52.44%. Since-2016
slices: `twolights` +11,219% / 54.46% cal / −51.52%;
`twolights_ndx` +5,898% / 45.70% cal / −52.44%. The
full-history spread (27.65% vs 27.70% CAGR, 0.82 vs 0.90
Sharpe) is the annualization convention only (calendar years
vs n/252; Sharpe = CAGR/vol in the runner). MaxDD is
identical on both windows.

## 10. Drawdown anatomy (observed, published window Feb 2010 → Nov 20, 2026)

- **2021-09-09 → 2023-05-26 (−51.5%, worst):** the 2022
  rate-driven bear — vol stayed under 28% and chips led at
  times through the grind, so the book kept stepping back
  into TQQQ (gear 3x 38.5% / 2x 22.3% / 0x 39.2% of the
  episode). The page's own series dates ITS worst drawdown
  2021-09-07 → 2022-01-27 (−44.71%) and recovers from there
  (Mar 2022 +23.47%) while ours keeps falling to May 3,
  2022 — the D8/D10 gap is a Feb–Mar 2022 re-entry
  difference, not a January exit. [observed]
- **2024-07-11 → 2025-09-18 (−40.8%):** the 2024–25 chop —
  repeated vol spikes and crash days kept flipping the gear,
  and the book gave back the 2024 rally. [observed]
- **2025-10-30 → 2026-04-21 (−37.0%):** the Oct 2025–Apr
  2026 selloff (chip-led, overlapping the Oct 12–16 chip
  crash week). [observed]
- **Published (page):** worst drop −45% (Feb 2010 → Nov
  2026); since 2016 −44.7%. Worst months Jan 2022 (−25.65%)
  and Apr 2022 (−26.10%); best months Mar 2022 (+23.47%),
  Jul 2022 (+29.39%), Jan 2023 (+32.43%). The strategy's risk
  is concentrated in 3x entries into rate-driven bears and in
  crash-day timing: one 3x down day is a portfolio-level
  event. [observed, published]

## 11. Maintenance

Modifying this strategy's logic, thresholds, universe, rebalance
cadence, cost handling or data sources MUST update, in the same
change: this spec (§§2–8), the file's 7-section docstring, and
the paper-map row's `results_comparison` if the validation story
changes. Stale docs are worse than no docs — mark "needs review"
rather than leaving wrong numbers. The runner trial figures live
in §9; if a later run moves them, update §9, the docstring's
WHERE TO FIND RESULTS, and the paper-map row together.
