# strategy_tqxmarketeffect — TradeQuantiX Market Effect (holiday seasonality)

Builder-grade implementation spec. Source of truth for the code:
`strategy_tqxmarketeffect.py` (root). Sandbox original (record):
`research/sandbox/sandbox_strategy_tqxmarketeffect.py`.

## 1. Source

- **Practitioner / author:** TradeQuantiX, "Systematic Trading with
  TradeQuantiX" newsletter (Substack). Not an academic paper; the
  code-bearing capstone post is paywalled.
- **Posts (the source set):**
  1. "Market Effect Research: Holiday Seasonality" (Part 1, ~Feb 2026) —
     https://www.tradequantixnewsletter.com/p/market-effect-research-holiday-seasonality
     SPY holiday seasonality, measured in **calendar days**.
  2. "Market Effect Research: Holiday Seasonality - Part 2" (2026-06-01) —
     https://www.tradequantixnewsletter.com/p/market-effect-research-holiday-seasonality-8fd
     Energy extension (UGA, USO, XOP; XLE deliberately excluded),
     measured in **trading-day offsets**.
  3. "Building the Market Effect Mini-Portfolio" (~2026-07-06) —
     https://www.tradequantixnewsletter.com/p/building-the-market-effect-mini-portfolio
     Combines five calendar systems into one mini-portfolio.
- **Literature:** `docs/literature/web/tqx-market-effect-miniportfolio/`
  (`source.md`, `paper-page.md`, `market-effect-part1.pdf`,
  `market-effect-part2.pdf`, `market-effect-miniportfolio.pdf`).
- **Replication status:** LABELED RECONSTRUCTION (PARTIAL),
  VALIDATED-STRUCTURAL. Every research fact the author states in text
  reproduces on our data (§9); no system-level P&L is published, so
  absolute mode levels are ours alone. Of the author's five wrapper
  systems, three are text-extractable and built here; turn-of-the-month
  and Turnaround Tuesday are excluded (scale-in parameters image-only;
  the library already carries rule replications of both —
  `strategy_turnmonth.py`, `strategy_turntuesday.py`).
- **Dedup (2026-10-22):** no root file implements this rule set.
  `strategy_preholiday.py` is Ariel (1990): 1 trading day pre-holiday,
  SPY only. `strategy_jetsholiday.py` is Pauchlyova/Quantpedia: JETS
  airlines D−4→D−1 / D−4→D+8 and a JETS−USO spread.
  `strategy_sellinmay.py` is the Halloween indicator.
  `strategy_electiondrift.py` is election-cycle drift.
  `strategy_commseas.py` is monthly (not holiday-anchored) commodity
  seasonality. Other TradeQuantiX root files (`strategy_tqxdiversifier.py`,
  `strategy_tqxminimom.py`, `strategy_turntuesday.py`) implement
  different TradeQuantiX series. The energy-holiday pair (§2, modes 1–3)
  is genuinely new to the library and is the promotion core; all 5
  modes ship, each its own row everywhere modes are displayed.

## 2. Modes

Registry: `TQXME_MODE_REGISTRY` in `strategy_tqxmarketeffect.py`,
aliased as `MODE_REGISTRY`. Class: `TqxMarketEffect`.

| # | Mode | Kind | Window | Rule (holding days) |
|---|---|---|---|---|
| 1 | `tqx_holgas_long8` | `long_pre` | 8 trading days | Long UGA on trading-day offsets −8…−1 vs each NYSE scheduled holiday; RF cash otherwise |
| 2 | `tqx_holgas_long10` | `long_pre` | 10 trading days | Long UGA on offsets −10…−1; RF cash otherwise (sensitivity variant, A2) |
| 3 | `tqx_holenergy_short` | `short_post` | 2 trading days | Short USO/UGA/XOP equal-weight (−1/3 each) on offsets +1…+2; cash weight 2.0 on those days, 1.0 otherwise; 1%/yr borrow drag in X (A5) |
| 4 | `tqx_holspy_long10` | `long_pre_cal` | 10 calendar days | Long SPY on trading days falling within the 10 calendar days before a holiday; RF cash otherwise (Part-1 definition, A7) |
| 5 | `tqx_minifolio` | `minifolio` | — | Equal 1/3 capital slots: mode 1's UGA long + mode 3's short basket (at 1/3 scale) + mode 4's SPY long, firing independently; RF cash is the residual |

### Per-mode parameters — `tqx_holgas_long8`

| Parameter | Value |
|---|---|
| tickers | `{"gasoline": "UGA", "cash": "RF"}` |
| kind / window | `long_pre` / 8 (trading-day offsets −8…−1) |
| weights on window days | UGA 1.0, RF 0.0 |
| weights off window | UGA 0.0, RF 1.0 |
| borrow / costs | none / 0 bp |

### Per-mode parameters — `tqx_holgas_long10`

Identical to `tqx_holgas_long8` except:

| Parameter | Value |
|---|---|
| window | 10 (trading-day offsets −10…−1) |

### Per-mode parameters — `tqx_holenergy_short`

| Parameter | Value |
|---|---|
| tickers | `{"crude": "USO", "gasoline": "UGA", "energy_eq": "XOP", "cash": "RF"}` |
| kind / window | `short_post` / 2 (trading-day offsets +1…+2) |
| legs | crude, gasoline, energy_eq (XLE excluded per the author) |
| weights on window days | USO −1/3, UGA −1/3, XOP −1/3, RF 2.0 (row sum 1.0) |
| weights off window | all legs 0.0, RF 1.0 |
| borrow | 1%/yr (`BORROW_ANN = 0.01`), folded into X: each shorted leg's gross relative is multiplied by `(1 + 0.01/252)` before accounting, so a flat leg bleeds −(1/3)·(0.01/252) per short day per leg (A5) |

### Per-mode parameters — `tqx_holspy_long10`

| Parameter | Value |
|---|---|
| tickers | `{"equity": "SPY", "cash": "RF"}` |
| kind / window | `long_pre_cal` / 10 **calendar** days: a trading day d is a holding day iff `h − 10 days < d < h` for some scheduled holiday h |
| weights on window days | SPY 1.0, RF 0.0 |
| weights off window | SPY 0.0, RF 1.0 |
| borrow / costs | none / 0 bp |

### Per-mode parameters — `tqx_minifolio`

| Parameter | Value |
|---|---|
| tickers | `{"gasoline": "UGA", "crude": "USO", "energy_eq": "XOP", "equity": "SPY", "cash": "RF"}` |
| kind | `minifolio` (no window key; composes the three systems above) |
| slot | 1/3 of capital per system |
| UGA-long system (pre8 mask) | UGA +1/3 |
| short system (post2 mask) | USO −1/9, UGA −1/9, XOP −1/9 |
| SPY-long system (calendar mask) | SPY +1/3 |
| overlap semantics | systems are stamped in the order UGA-long → short → SPY-long, and a later stamp **overwrites** an earlier stamp on any shared leg (UGA is shared by the long and short systems — on a day both fire, the short's −1/9 UGA replaces the long's +1/3; the weights are NOT added) |
| cash | recomputed day by day after all three systems are stamped: `RF = 1 − Σ(risky weights)`, so every row still sums to 1.0 |
| borrow | the short system's 1%/yr borrow is **not** applied in this mode (the borrow adjustment in the code is gated on `kind == "short_post"` only) — a known, preserved sandbox behavior, disclosed here rather than silently changed at promotion |

## 3. Universe and ticker roles

- Roles are per-mode (see §2 tables). There is no global cash ticker:
  cash in every mode is the French daily risk-free rate series, column
  name `"RF"` (`CASH_ANN`).
- Tradable tickers across the file: UGA (gasoline), USO (crude),
  XOP (energy equities), SPY (equities). XLE appears nowhere — the
  author excludes it from both energy systems.

## 4. Data

- `data/taa_prices.csv` — daily closes for USO, XOP, SPY (calendar-daily
  panel; weekend/holiday rows are NaN). Via `ensure_cache`
  (registered; builder `data/pull_taa_prices.py`).
- `data/french_rf_daily.parquet` — French daily RF (decimal per-day
  rate; the code divides the file's percent values by 100). Via
  `ensure_cache` (registered; builder `data/pull_french_industry_daily.py`).
- `data/nyse_scheduled_holidays.csv` — scheduled NYSE holidays,
  1990–2030, column `date`. Via `ensure_cache` (**MANUAL_STEPS only —
  no builder**; a missing file fails loudly naming the manual rebuild:
  pandas_market_calendars NYSE schedule 1990–2030, one-off closures
  dropped). One-off closures (9/11, Sandy, days of mourning) are not
  in the file and are excluded by construction.
- **UGA — Yahoo live download (gap, D1):** UGA is not in
  `taa_prices.csv` and has no `ensure_cache` cache. `_load_panel()`
  calls `yfinance.download("UGA", start="2008-01-01", auto_adjust=True)`
  and takes adjusted `Close`. **Coordinator follow-up (ensure_cache
  need):** add a builder (e.g. `data/pull_tqxmarketeffect_uga.py`)
  and register `"tqxmarketeffect_UGA_daily.csv"` in
  `data/ensure_cache.py`, then switch `_load_panel()` to read it;
  until then every fresh process downloads UGA live, exactly as the
  validated sandbox did.
- Panel assembly (`_load_panel`, cached per process in `_px_cache`):
  panel + RF + UGA merged on the calendar-daily index; duplicate index
  rows dropped (first kept); index tz-stripped and normalized to
  `datetime64[ns]`; zeros replaced with NaN.
- Per-mode trading index: rows where **every non-cash leg of that
  mode** has a price (`px[need].dropna().index`). All offset arithmetic
  (§5) is on this trading-day index, never on calendar rows. This is
  what binds each mode's start: energy modes 2008-02-28 (UGA), SPY
  mode 1993-01-29.

## 5. Signal computation

Notation: `dates` = the mode's trading index (§4); `hols` = scheduled
holiday dates (ex-ante — known years in advance, so anchoring to a
future holiday is point-in-time correct; no price data after the
decision date is ever used).

1. **Trading-day offsets** (`_holiday_offsets`): for each holiday `h`,
   `ins = searchsorted(dates, h)` (the insertion point — `h` itself is
   a non-trading day). Raw offset of trading day at position `p` is
   `d = p − ins`, remapped `d → d + 1` when `d ≥ 0`. Hence the last
   trading day before `h` is −1 and the first after is **+1** (there
   is no offset 0). Only `|d| ≤ 12` is kept, and each trading day
   takes the offset of its **closest** holiday (smallest `|d|`).
   **Tie-break:** when two holidays are equidistant (this occurs on
   real data — 60 SPY-index days, e.g. ±5/±8 windows in early
   January), the **earlier holiday wins**: the implementation
   iterates holidays in file order (chronological) and updates the
   assignment only on a strict improvement (`cand.abs() < off.abs()`),
   so a tied day keeps the positive offset of the earlier holiday
   and is NOT a pre-window holding day.
   (The `d ≥ 0 → d + 1` remap is the fixed post-holiday off-by-one:
   an earlier mapping put the first post-holiday day at 0 and the
   author's day-+1 fact failed to reproduce.)
2. **Exposure masks** (on holding days): `pre8 = −8 ≤ off ≤ −1`,
   `pre10 = −10 ≤ off ≤ −1`, `post2 = 1 ≤ off ≤ 2`.
3. **Calendar mask** (SPY Part-1 rule, A7): `cal = ∃h: h − 10d < date < h`
   in calendar time, evaluated over the trading index.
4. **Weights B (decision-date encoded, Convention A):** B starts as
   risky 0.0 / RF 1.0 on every trading day. For each holding day at
   position `i ≥ 1`, the mode's target weights are written at row
   `i − 1`. The runner's `B.shift(1)` therefore lands the exposure
   exactly on the holding day. This is NOT an inner execution shift —
   it is the standard decision-at-prior-close encoding for a rule
   whose holding day is known ex ante from the calendar (same
   treatment as `strategy_preholiday.py` / `strategy_jetsholiday.py`).
   Mode targets are in the §2 tables; `minifolio` stamps its three
   systems in the order UGA-long, short, SPY-long (later stamps
   overwrite shared legs — §2 minifolio table) and then recomputes
   RF as the residual.
5. **Gross relatives X:** for price columns, `X = 1 + pct_change`
   (no fill); for RF, `X = 1 + rate` with NaN rate → 0 (never a
   pct_change of the rate level — sandbox defect #1, fixed there and
   carried over). For `tqx_holenergy_short` only, each shorted leg's
   X is multiplied by `(1 + 0.01/252)` (borrow, §2).

## 6. Accounting

- Portfolio daily return: `Σ_i B[i, t−1] · (X[i, t] − 1)` (the
  `AlgoResult` / runner convention); equity = cumprod from 1.0.
- B row sums are exactly 1.0 on every row of every mode (long modes:
  1.0 risky or 1.0 RF; short mode: −1.0 risky + 2.0 RF; minifolio:
  RF is the residual by construction).
- Costs: 0 bp in all modes except the short mode's labeled 1%/yr
  borrow (in X, §5 step 5). The minifolio's short slot carries no
  borrow (see the §2 minifolio note).
- Headline stats use the runner convention
  (`utils_plotting.compute_stats`: calendar-year CAGR,
  Sharpe = CAGR / vol).

## 7. Panel contract / warmup

- Class declares `SELF_LOADING = True`: `Algo.prepare_panel` returns
  the runner's panel untrimmed and the strategy ignores it.
  `run_daily_direct` self-loads when `prices_daily` is None **or**
  lacks any required column for the mode (the runner's per-mode panel
  has neither UGA nor RF); `run()` always self-loads.
- The strategy's own contract is **full-panel, no indicator warmup**:
  the rule is a pure calendar rule (no rolling indicators), so the
  complete self-loaded panel is used and the track record starts at
  the first date where all of the mode's legs trade (§4). B is an
  explicit cash decision (RF 1.0) on every emitted day — there is no
  warmup period and no zero-filled abstention region, because the
  calendar is known for every emitted date.

## 8. Promotion plumbing vs the sandbox build (what changed, exactly)

1. `REPO_ROOT` resolves one level (this file's directory) instead of
   three (the sandbox file's location).
2. `DATA_SOURCES` declared; `SELF_LOADING = True`; incomplete supplied
   panels are ignored in favor of the self-loaded panel; a `run()`
   override always self-loads. (The sandbox, run through the runner,
   would have received a panel with no UGA/RF and failed/degraded.)
3. The holiday calendar is read via
   `ensure_cache("nyse_scheduled_holidays.csv")` instead of a direct
   path join — same file, same bytes.
4. `from_registry` / `__init__` registry hygiene: the instance stores
   a `.copy()` of the registry entry with its nested `tickers` dict
   copied (`self.config`, `self.tickers`). The sandbox read only the
   mode name; behavior is unchanged.
5. Nothing else: windows, masks, the offset remap, the calendar-day
   SPY rule, leg selection, weights, the borrow treatment (including
   its absence in `minifolio`), X construction, and the validation
   entry point are the sandbox logic verbatim (verified by a code
   diff at promotion: only items 1–4 differ).

## 9. Validation

Research-fact replication (our data, author's published charts):

| Fact | Author | Ours |
|---|---|---|
| UGA day +1 mean | most negative bar in the chart | −0.5421%/d, the most negative offset |
| UGA pre-holiday 8d vs base | ~3× a random window | +0.2431%/d vs +0.0485%/d = 5.0× |
| USO day +1 | give-back concentrated day +1 | −0.3585%/d |
| XOP day +1 | give-back day +1 | −0.2535%/d |
| SPY pre-holiday 10 calendar days vs base | ~2× a random window | +0.1044%/d vs +0.0504%/d = 2.07× |
| SPY same window in trading days | (not the author's definition) | 0.92× — the definition matters (A7) |

Mode backtests (standalone `run_validation()`,
`utils_plotting.compute_stats`):

| Build | Mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|---|
| Sandbox | `tqx_holgas_long8` | 2008-02-28 → 2026-10-21 | 16.24% | 0.93 | −28.35% |
| Sandbox | `tqx_holgas_long10` | 2008-02-28 → 2026-10-21 | 14.39% | 0.75 | −34.49% |
| Sandbox | `tqx_holenergy_short` | 2008-02-28 → 2026-10-21 | 5.15% | 0.53 | −33.81% |
| Sandbox | `tqx_holspy_long10` | 1993-01-29 → 2026-10-21 | 5.90% | 0.75 | −24.11% |
| Sandbox | `tqx_minifolio` | 2008-02-28 → 2026-10-21 | 9.77% | 1.24 | −10.41% |
| Root (2026-10-22, +1 trading day) | `tqx_holgas_long8` | → 2026-10-22 | 16.25% | 0.93 | −28.35% |
| Root (2026-10-22, +1 trading day) | `tqx_holgas_long10` | → 2026-10-22 | 14.40% | 0.75 | −34.49% |
| Root | other three modes | as sandbox | unchanged to 2dp | — | — |

Vs the author's mini-portfolio example (~3.3% CAGR / −2.35% MaxDD /
1.96% vol, five systems, inverse-vol sizing, ~30% max exposure):
levels are NOT comparable (different construction — 3 systems, equal
1/3 slots); direction and risk profile (positive, shallow drawdown,
low time-in-market) match. Verdict: **VALIDATED-STRUCTURAL**.

## 10. Labeled assumptions (from the code; none silently guessed)

- **A1 (scale-in):** the author scales into trades over the window and
  across parameter sets — image-only. We implement binary in/out at
  the published window edges.
- **A2 (8-day window):** "around 8 market days" is the author's point
  estimate; the 10-day energy mode is our sensitivity variant.
- **A3 (short construction):** timing and leg selection are the
  author's; equal-thirds sizing is ours.
- **A4 (wrapper sizing):** the author's inverse-volatility, ~30%-cap
  sizing is not text-reproducible; `minifolio` uses equal 1/3 slots.
- **A5 (borrow):** 1%/yr on short legs, in X (short mode only, §2).
- **A6 (excluded systems):** turn-of-the-month and Turnaround Tuesday
  excluded (image-only scale-ins; paywalled code; library already
  carries both effects).
- **A7 (calendar vs trading days):** SPY Part-1 in calendar days,
  energy Part-2 in trading-day offsets — exactly as the author
  measured each. Not interchangeable.
- **D1 (data):** UGA not in the repo panel; Yahoo adjusted closes.
- **D2 (calendar):** the repo NYSE scheduled-holiday file stands in
  for the author's "federal holidays" (it includes Good Friday etc.).

## 11. Maintenance

Modifying this strategy's logic, thresholds, universe, rebalance
cadence, or data sources MUST update, in the same change: this spec
(§§2–8), the file's 7-section docstring, the CI test if any asserted
number moves, and the paper-map rows' `results_comparison` if the
validation story changes. Stale docs are worse than no docs — mark
"needs review" rather than leaving wrong numbers.
