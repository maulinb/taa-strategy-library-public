# strategy_chipleader — Tactfolio Chip Leader v3 (2026)

Builder-grade implementation spec. Source of truth for the code:
`strategy_chipleader.py` (root). Sandbox original (record):
`research/sandbox/sandbox_strategy_chipleader.py`.

## 1. Source

- **Site / author:** Tactfolio (@tactfolio), "Chip Leader",
  Version 3, published November 11, 2026.
- **URL:** https://tactfolio.com/s/tactfolio/chip-leader
- **Replication status:** LABELED RECONSTRUCTION (PARTIAL) of a
  practitioner strategy page (rules fully specified in the intro
  paragraph and the Rules section). Validation: PARTIAL, 6/6
  tolerance checks (see §9). Captured source in the repo:
  `docs/literature/web/tactfolio/` (`source.md` claims ledger +
  `page-text.md` full page copy; practitioner web source, no PDF —
  no working headless-Chrome PDF route in this environment).
- **Author's own caveats (they carry into this spec):** "The rules
  were chosen on the same history they are tested on, so the
  backtest flatters it." "It uses leverage, so it can lose a lot
  quickly." The live record starts Nov 11, 2026 — everything
  before that is in-sample backtest. There is NO out-of-sample
  window yet; do not present this as a verified system.
- **Promotion:** Nov 15, 2026, branch `promote/chipleader`, from
  the Nov 14 sandbox build at Maulin's direction (fix-all program
  scope expansion). Promotion changes were plumbing only (repo-root
  paths, literature capture); no rule, threshold, universe, or
  data change.

## 2. Modes

| Mode | Meaning |
|---|---|
| `chipleader` | The author's rule exactly as published (gross of costs; cost variants are diagnostics only, not modes). |

Registry: `CHIPLEADER_MODE_REGISTRY` in `strategy_chipleader.py`,
aliased as `MODE_REGISTRY`. One mode, one row — modes are never
collapsed.

### Per-mode parameters — `chipleader`

| Parameter | Value |
|---|---|
| ratio_ma_days | 126 (SMH/QQQ 126-day average, including today) |
| yield_lookback | 63 sessions (2-year yield change) |
| yield_max_rise_pp | 0.4 (max rise, percentage points) |
| crash_sigma_window | 63 sessions (QQQ crash sigma, excluding today) |
| crash_sigma_mult | 2.0 (crash = daily return worse than −2σ) |
| crash_memory_days | 21 sessions (crash-day lockout) |
| warmup_holding | BIL (cash during the indicator warmup) |
| tickers.levered3x | TQQQ |
| tickers.levered2x | QLD |
| tickers.cash | BIL |
| tickers.semi_signal | SMH |
| tickers.index_signal | QQQ |

## 3. Universe and ticker roles

Fixed 5-ticker universe (per-mode `tickers` dict in the registry;
per-algorithm ticker-role convention):

| Role | Ticker |
|---|---|
| levered3x (held) | TQQQ |
| levered2x (held) | QLD |
| cash (held) | BIL |
| semi_signal (input only — never held) | SMH |
| index_signal (input only — never held) | QQQ |

SMH and QQQ are signal inputs only. The strategy holds exactly one
of TQQQ / QLD / BIL at 100% at all times. All five tickers are real
ETFs with history back to at least Feb 2010 (TQQQ inception
Feb 11, 2010 is the binding start).

## 4. Data

- Prices: daily adjusted closes for TQQQ/QLD/BIL/SMH/QQQ.
  Standalone validation uses yfinance (`auto_adjust=True`).
  The runner uses the shared panel `data/taa_prices.csv`
  (calendar-day index with weekend all-NaN rows — the strategy
  drops all-NaN rows itself; see §7).
- Rates: FRED DGS2 daily (2-year Treasury yield, percent).
  The repo's `fred_cache.csv` carries DGS2 on a MONTHLY grid only
  and `fred_daily_cache.csv` carries only BAMLH0A0HYM2, so neither
  can supply the daily series. The strategy keeps its own cache
  at `data/dgs2_daily.csv` (gitignored): read it if present, else
  fetch the public FRED fredgraph.csv (no API key) and save it.
  Fail LOUDLY if both fail — never silently degrade to a monthly
  series (the 63-session change would be meaningless on monthly
  data). Declared in `DATA_SOURCES` as `fred: ["DGS2"]`;
  `yahoo: [TQQQ, QLD, BIL, SMH, QQQ]`; `fmp: []`.
- DGS2 alignment: reindexed to the equity trading-day index and
  forward-filled across bond holidays (e.g. Veterans Day: equities
  trade, FRED has no quote).

## 5. Signal pipeline (per trading day t, closes only)

All indicators use data through close t only (no lookahead).
Weights `B_d[t]` decided at the close of day t earn the return of
day t+1 via the runner's `B.shift(1)` convention — i.e. trading
AT the close of day t, the author's "same-day close" execution.

1. **Leadership:** `ratio = SMH / QQQ` (adjusted closes);
   `lead[t] = ratio[t] > mean(ratio[t-125..t])` — the 126-day
   average INCLUDING today. The page does not say "prior 126
   days"; the exclusive-today variant was tested and is worse
   (CAGR 48.06% vs 48.44%).
2. **Calm rates:** `dchg = DGS2[t] − DGS2[t-63]` (63 TRADING
   sessions earlier on the aligned price index);
   `calm[t] = dchg <= 0.4` percentage points.
3. **Crash day:** `crash[t] = QQQ daily return < −2 × sigma63[t]`,
   where `sigma63[t]` is the sample std (ddof=1) of QQQ daily
   returns over the 63 sessions BEFORE t (t-63..t-1, excluding
   today). A population-std (ddof=0) variant was tested: identical
   results (48.44%), so the choice is immaterial.
4. **Crash memory:** `crash21[t]` is True if ANY crash day
   occurred in the trailing 21 sessions INCLUDING today
   (t-20..t).
5. **Priority (strict):** TQQQ leg first (`lead & calm` → 100%
   TQQQ); else QLD iff no crash day in the last 21 sessions;
   else BIL. One holding at a time, 100%.
6. **Validity / warmup:** no indicator is valid until all three
   windows are computable (binding constraint: the 126-day ratio
   MA; first valid signal Aug 11, 2010, 126 sessions after TQQQ
   inception Feb 11, 2010). During warmup the strategy holds 100%
   BIL — cash, not a fabricated signal — so the equity curve
   starts Feb 11, 2010, matching the author's window. (The
   uninvested variant, curve starting at first signal, gives CAGR
   50.24% instead of 48.44%; both are reported in the docstring.)

## 6. Accounting

- `X` = daily price relatives per holding (`pct_change + 1`,
  NaN → 1.0); portfolio return `Σ_i B_{i,t-1} (X_{i,t} − 1)`.
- Gross of costs in the headline run. Cost diagnostics (one-way
  cost on full NAV per switch day; 290 switches): 20 bps →
  CAGR 43.36%; 40 bps → 38.44% (author: 41.74% / 31.81% — the
  author's cost model charges more per rebalance than ours;
  direction matches, level differs).
- Equity = cumprod(1 + daily return). Sharpe = mean/std of daily
  returns × √252. The runner's `compute_stats` annualizes CAGR by
  calendar years and reports Sharpe = CAGR/vol — small convention
  differences vs the standalone figures are expected (see §9).

## 7. Panel contract / warmup

- `prepare_panel` returns the panel UNTRIMMED (panel-contract
  override, same pattern as `strategy_tqqquptrend.py`): the
  126-day SMH/QQQ ratio MA is computed on full history inside
  `run_daily_direct`, and positions start at TQQQ inception
  (Feb 2010) with BIL held through the warmup. The default
  contract (drop any row with a NaN ticker) would trim the
  1,181-column runner panel to the intersection of ALL tickers'
  validity before the MA is computed, destroying the warmup
  history.
- `run_daily_direct` drops all-NaN rows itself (the runner panel
  is calendar-day with weekend NaN rows) and starts holdings at
  the first date all five tickers exist. **Weekend rows must be
  dropped, not filled:** an early ffill-based panel test gave
  wrong numbers (42.34%/−61.45%) because ffill inserts fake
  sessions into the rolling windows.
- No weights are emitted before the first valid signal except
  the warmup BIL holding (§5 step 6). Zero-weight rows after the
  start are real decisions, not warmup filler.

## 8. Runner encoding

None — the mode returns the real `B`/`X` (3 columns TQQQ/QLD/
BIL). The runner recomputes returns as
`(B.shift(1)·(X−1)).sum(1)` and reproduces the standalone equity
on the same panel to within the known 0.7pp panel-handling spread
(§9). No synthetic encoding, no cost term, no placeholder result.

## 9. Validation

Published (Tactfolio Chip Leader v3, Feb 11, 2010 → Nov 13, 2026):
CAGR +49.65%, vol 38.93%, Sharpe 1.23 (1.19 over T-bills),
MaxDD −39.53%, $1 → $857.17; since-2016 61.4%/yr; current
allocation 100% BIL. Benchmarks: SPY B&H 14.3%/−34%/9.37x;
TQQQ B&H 39.9%/−82%.

**Standalone (yfinance, Feb 11, 2010 → Nov 13, 2026, BIL warmup,
gross):**

| | CAGR | Vol | Sharpe | MaxDD | $1 → |
|---|---|---|---|---|---|
| Ours | +48.44% | 37.88% | +1.24 (1.20 over T-bills) | −41.74% | $748.08 |
| Published | +49.65% | 38.93% | 1.23 (1.19) | −39.53% | $857.17 |

Gaps: CAGR −1.21pp, vol −1.05pp, Sharpe +0.01, MaxDD 2.21pp
deeper. Benchmarks reproduce exactly on the same panel (SPY
14.29%/−33.72%/9.37x; TQQQ 39.99%/−81.66%). Since-2016:
+60.04%/yr (published 61.4%). Current allocation 100% BIL —
matches the author's published allocation exactly. Allocation
shares (valid days): TQQQ 49.4%, QLD 23.2%, BIL 27.4%;
290 switches (~17/yr).

**Runner-panel cross-check (Nov 14, 2026, `data/taa_prices.csv`
→ Nov 10, 2026):** CAGR +49.15%, vol 38.99%, Sharpe +1.22,
MaxDD −41.74%, $1 → $808.00 — closer to published (CAGR gap
only −0.50pp, vol +0.06pp, Sharpe −0.01). The 0.7pp CAGR spread
between the two price snapshots is vendor/snapshot sensitivity,
not a rule error. The MaxDD gap (−41.74% vs −39.53%) persists on
both panels and is the one unexplained residual.

**Full runner trial (`run_all_strategies.py --strategy
strategy_chipleader --speed-run --no-plots --stale-days 30`,
Nov 15, 2026, promotion branch, data as of Nov 10, 2026;
`data/final_summary_report.strategy_chipleader.csv`):**

| | CAGR | Vol | Sharpe | MaxDD |
|---|---|---|---|---|
| Runner `chipleader` | +50.55% | 38.27% | +1.32 | −36.08% |
| Published | +49.65% | 38.93% | 1.23 | −39.53% |

`OK ChipLeader [chipleader] CAGR=50.55% Sharpe=1.32`. 1 mode
planned, 0 omitted, 2 runs (SPY Buy & Hold 10.68%/0.59/−55.19%
alongside). Window 2010-02-11 → 2026-11-10; MaxMonthlyDD
−26.88%, WorstMonth −25.60%, YTD +56.66%, 1YR +46.78%, current
BIL 100.0%, 0 warnings. (`--stale-days 30` because the panel was
2 sessions behind and offline top-ups retry-loop; trial 1 without
it stalled in the freshness retry loop and was killed.)

**Why the runner differs from the standalone (known, labeled):**
the runner loads the panel via `data_loader.
load_prices_with_fallback(force_local=True)`, which returns
`prices.ffill()`, then keeps a weekday calendar (Sat/Sun dropped).
The ~156 market-holiday weekdays in the window (9–11/year) thus
carry forward-filled prices instead of NaN, so
`run_daily_direct` keeps them as sessions: the rolling windows
count holidays, and each holiday's `B` earns the next trading
day's return. The standalone drops those rows (all-NaN). That is
the whole gap: runner 50.55%/1.32/−36.08% ($944.67) vs
panel-standalone 49.15%/1.22/−41.74% ($808.00) on the same file.
The runner's figures are the library-canonical ones; the
standalone's are the paper-faithful trading-day ones. Whether
daily strategies should drop holiday rows in `prepare_panel` is
an open question for Maulin — NOT changed in this promotion (the
ffill is library-wide loader behavior, not this strategy's bug,
and the runner's numbers are closer to published on CAGR).

**Runner-contract verification (Nov 15, 2026, promotion branch,
in-memory harness replaying the runner's discovery + `run_algo`
path on `data/taa_prices.csv`):** discovery yields exactly the 5
declared tickers via both the object-walk and the source-AST
paths; 1 mode planned, 0 skipped; `res.B` (4213×3) and `res.X`
(4213×3) present, no NaN, rows sum to 1; panel-standalone rebuild
CAGR +49.15% / vol 38.99% / Sharpe +1.22 / MaxDD −41.74% /
$808.00 — the Nov 14 runner-panel cross-check reproduced.
Standalone on the same cleaned panel: 48.44%/37.89%/1.23/−41.74%
($745.31), 6/6 tolerance checks, verdict PARTIAL. Current
allocation 100% BIL.

Variants tested (all BIL warmup): σ ddof=0 identical (48.44%);
126-day MA excluding today 48.06%; crash σ including today
48.42%; MA with min_periods=1 (early start) 47.40%. The base spec
is the closest to published on every variant axis, so the
residual gaps are NOT a spec error: most plausibly the author's
price vendor / dividend handling and cost model differ from
yfinance adjusted closes + our per-switch cost.

## 10. Drawdown anatomy (observed, Feb 2010 → Nov 2026)

- **Jul 2024 → Feb 2025 (worst, −41.74%):** peak Jul 10, 2024 →
  trough Feb 27, 2025, recovered Sep 18, 2025. Cause: semi
  rotation + tariff shock. Mechanism: SMH rotated down sharply
  from July 2024 while the 126-day ratio MA was still above water,
  so the strategy held TQQQ into the rotation; the Feb 2025
  tariff selloff then hit the QLD leg. Lesson: the leadership leg
  is the slow gate; a fast rotation can do most of its damage
  before the MA flips. [observed]
- **Sep 2021 → May 2022 (−37.81%):** peak Sep 7, 2021 → trough
  May 3, 2022, recovered Feb 1, 2023. Cause: rate-hike bear
  (grinding). Mechanism: the 2-year rose >0.4pp/63d early in the
  hiking cycle, so the strategy stepped down to QLD/BIL — but the
  step-down lagged the first leg down, and QLD exposure through
  the winter/spring 2022 grind still cost ~−29% intra-year.
  Lesson: a CHANGE-based rates gate fires only after rates have
  already moved; the first 0.4pp of the move is unhedged.
  [observed]
- **Oct 2025 → Mar 2026 (−31.85%):** peak Oct 29, 2025 → trough
  Mar 26, 2026, recovered Apr 14, 2026. Cause: sharp QQQ
  drawdown while fully levered. Mechanism: ~100 of 102
  peak→trough sessions in TQQQ — both gates were green going in,
  the crash gate fired only after the damage started, and the
  21-day memory then kept it in BIL through the early rebound.
  Lesson: when both gates are green the strategy is maximally
  exposed with no airbag; the crash gate is reactive, not
  predictive. [observed]
- **Counter-example (observed, honest):** COVID Mar 2020 — the
  crash gate worked exactly as designed (all 22 March sessions in
  BIL, Feb–Apr 2020 +26.08%, maxDD −9.58%). The gates are not
  uniformly slow; the crash tripwire is fast, the leadership and
  rates gates are slow. The strategy's risk is concentrated in
  slow-gate failures, not in crash cascades.

## 11. Maintenance

Modifying this strategy's logic, thresholds, universe, rebalance
cadence, cost handling or data sources MUST update, in the same
change: this spec (§§2–8), the file's 7-section docstring, and the
paper-map row's `results_comparison` if the validation story
changes. Stale docs are worse than no docs — mark "needs review"
rather than leaving wrong numbers. The full runner trial has
landed (§9, Nov 15, 2026: 50.55%/1.32/−36.08%); if a later run
moves those numbers, update §9, the docstring's WHERE TO FIND
RESULTS, and the paper-map row together.
