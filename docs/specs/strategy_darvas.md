# Implementation Spec — Darvas Box Breakout System

**File:** `strategy_darvas.py` (class `Darvas`)
**Source:** Nicolas Darvas, "How I Made $2,000,000 in the Stock Market"
(Harper & Row, 1960).
**Replication status:** LABELED RECONSTRUCTION — Darvas published trade
anecdotes, not a backtest series; validation is vs benchmarks (EW PIT
S&P 500), reported honestly as such. All quantified parameters below are
the implementer's choices.
**Spec scope:** the two modes `darvas_box` and `darvas_box_tight`.
PIT discipline throughout: membership via `data/investable_universe.py`
(`members_on("sp500", date)`); price panel
`data/sp500_ohlcv.parquet` (786 S&P 500 names from 2015).

## 1. Modes

| Mode | Stop rule | Description |
|---|---|---|
| `darvas_box` | `bottom` | Box-bottom trailing stop (baseline, kinder) |
| `darvas_box_tight` | `top` | Stop just under the broken box-top level (Darvas's original tight stop; more whipsaw, smaller losses per failure) |

Both modes share universe, box/breakout definitions, and execution.
Constants: `BOX_WIN = 60`, `FRESH_WIN = 20`, `VOL_MULT = 1.25`,
`HIGH_WIN = 252`, `HIGH_PCT = 0.90`, `TOP_N = 30`,
`GAMMA = 0.0002` (2 bps half-turnover cost).

## 2. Universe (exact tickers and roles)

- **Dynamic PIT S&P 500 screen** — no fixed tickers. At each monthly
  formation date T, the candidate set is `members_on("sp500",
  T.date().isoformat())` intersected with the OHLCV panel columns.
- **Data:** `data/sp500_ohlcv.parquet` (daily Open/High/Low/Close/Volume,
  adjusted; coverage 2015+). Delisted ever-members missing from history
  cannot be traded — **CAGRs are UPPER BOUNDS** (survivorship/PIT note in
  the file).
- **No cash ticker declared** (`_TICKERS = {"cash": None}`); an empty
  signal month holds nothing (the honest engine keeps residual weight as
  uninvested cash — §9).

## 3. Data inputs and point-in-time timing

- Daily OHLCV panel, self-loaded (`load_ohlcv()`); `run(S)` **ignores**
  the runner's panel entirely.
- All box/breakout/volume indicators use data **strictly before**
  month-end T (shifted box tops, trailing windows ending at T).
- **Monthly formation; next-open execution** (honest engine, §9).

## 4. Signal computation

All panels below are daily, per ticker, then sampled at month-end.

**Step 1 — box (60 trading days):**

box_top(d) = max(High over trailing 60 trading days)   # rolling(60).max()
box_bot(d) = min(Low  over trailing 60 trading days)   # rolling(60).min()

**Step 2 — breakout (fresh cross above the PRIOR box top):**

crossed(d)  = Close(d) > box_top(d−1)          # above the previous box top
fresh_cross = crossed AND NOT crossed(d−1)      # the cross day itself
fresh(d)    = any fresh_cross in the last 20 trading days
             (fresh_cross.rolling(20, min_periods=1).max() > 0)

**Step 3 — volume confirmation:**

vavg(d)  = mean(Volume over trailing 50 trading days, min_periods=40)
vratio(d) = Volume(d) / vavg(d)
bo_vr(d) = max vratio on fresh_cross days over the last 20 trading days
breakout needs bo_vr ≥ 1.25 on the cross day.

**Step 4 — new-highs filter (Darvas bought only new-high ground):**

hi252(d) = max(High over trailing 252 trading days, min_periods=200)
near_high(d) = box_top(d) ≥ 0.90 × hi252(d)

**Step 5 — breakout flag:**

breakout(d) = fresh(d) AND near_high(d) AND (bo_vr(d) ≥ 1.25)

**Step 6 — stop reference (tight mode):**

bo_level(d) = the broken box-top level = box_top(d−1) on fresh_cross
days, carried forward as the max over the last 20 trading days.
(The tight stop sits just under the breakout level; the breakout must
still hold above the old box top.)

**Step 7 — monthly formation.** All daily panels are sampled at month-end
(`month_end(..., "last")`). For each month-end T from the 13th on
(`months[12:]` — 252-trading-day high warmup):

members = PIT S&P 500 members at T present in the panel
stop_lvl = bo_level(T) for tight, box_bot(T) for baseline
qual = members with breakout(T) True AND stop_lvl(T) non-NaN
       AND Close_m(T) > stop_lvl(T)

The hold rule is the rising-box trailing stop, mechanized: the box is
recomputed monthly, so the stop trails upward with the stock. A name is
dropped at the next formation once its month-end close no longer exceeds
the stop level.

**Step 8 — selection:** if qual is non-empty, rank by bo_vr(T)
descending, take the **top 30**, equal-weight 1/len(picks).
(Ranking sort: `sort_values(ascending=False)` default quicksort — tie
order not deterministic; flagged in §6.)

## 5. Portfolio construction

- Monthly formation: equal-weighted top-30 (or fewer if fewer qualify)
  breakout names.
- Long-only. Empty qualifier month → 100% cash (residual).
- Positions are re-formed **every month** (names must re-qualify; the
  stop rule drops breakdowns at the next formation).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Top-30 ranking ties (equal bo_vr) | **Not deterministic** (pandas quicksort) — flagged ambiguity; a builder should impose a stable rule |
| Stop comparison | Strict `Close_m(T) > stop_lvl(T)`; equality → dropped |
| New-highs filter | Strict `box_top ≥ 0.90 × hi252`; equality passes |
| Volume | Strict `bo_vr ≥ 1.25`; equality passes |
| Breakout freshness | Cross must be within the last 20 trading days (older breakouts don't qualify) |
| No pyramiding | Documented omission — position sizing is fixed equal-weight |

## 7. Gates/filters

- **New-highs filter** (§4 Step 4): box top ≥ 90% of the 252d high.
- **Volume confirmation** (1.25× 50d average on the breakout day).
- **Freshness** (breakout within 20 trading days).
- **Trailing stop** (box bottom / box top) as the hold/exit rule.

## 8. Warmup, validity, and start of track record

- 252-trading-day high warmup → formations start at `months[12:]`
  (~12 months after panel start).
- Reference track record: **2016-02-01** (OHLCV panel starts 2015).
- **Panel contract: EXEMPT / SELF-LOADING.** The class declares
  `PIT_MANAGED_UNIVERSE = True`; `run()` ignores the runner's panel and
  self-loads `data/sp500_ohlcv.parquet`. The runner pre-trim is
  inapplicable — no panel contract needed (this is one of the ~50 exempt
  files in `~/workspace/pretrim_analysis.md`).
- PIT discipline: membership and all indicators are strictly
  point-in-time; still, **delisted ever-members missing from FMP history
  cannot be traded, so reported CAGRs are upper bounds**.

## 9. Rebalance schedule and execution timing

- **Monthly formation, honest next-open execution** (`_run_open`,
  fixed 2026-10-15 per #177):
  - The monthly weights decided at month-end T trade at the **open of
    the next trading day** (`trade_map[next trading day after T]`).
  - The **overnight gap (close→open) accrues to the OLD position**; the
    new position earns **intraday (open→close) only**, minus
    `GAMMA × half-turnover` (2 bps).
  - Weights drift between formations (buy-and-hold of the formed
    portfolio, renormalized daily).
- **Runner-facing encoding (fill-aware X):** the honest daily return
  R[d] is encoded uniformly into `X_d[d]` so that the runner's
  `B.shift(1)[d] @ (X_d[d] − 1) == R[d]` to machine precision. Days where
  B = 0 but R ≠ 0 (e.g. cash-entry day: overnight gap on the old position
  plus exit costs) cannot be encoded with zero weights and are counted in
  `res.n_cash_mismatch_days` (rare; the runner misses those days'
  returns).
- `res.equity_net` = the honest simulated equity; `res.daily_turnover`
  and qualifier coverage (`_coverage`) are recorded for diagnostics.

## 10. Worked example (illustrative, not backtest output)

At month-end T, ticker XYZ: 60d box top = $102 (prior day), box bottom =
$88; XYZ closed at $103.50 twelve trading days ago on 1.6× average volume
(fresh cross, volume confirmed); 252d high = $110 → box top $102 ≥
0.9×$110 = $99 (new-highs filter passes); stop level (baseline) = $88;
month-end close $101 > $88 (still above the stop). XYZ qualifies with
bo_vr = 1.6. If it ranks in the top 30 by bo_vr across all qualifiers, it
gets 1/30 ≈ 3.33% at the next open. Next month, if its month-end close
falls below the recomputed (higher) box bottom, it is dropped at the
following formation — the rising-box stop, mechanized.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `darvas_box`: **10.80% CAGR / 0.65 Sharpe / −32.12% MaxDD**
  (2016-02-01 → 2026-10-09).
- `darvas_box_tight`: **11.35% CAGR / 0.66 Sharpe / −25.02% MaxDD**
  (2016-02-01 → 2026-10-09).

Strategy-specific validation detail: `data/darvas_validation_20261012.csv`
(CAGR/Sharpe/MaxDD plus annualized turnover and average qualifier count).
No published target exists (labeled reconstruction).

## 12. Known deviations

1. **Telegram daily highs/lows → daily OHLCV panel;** 60-trading-day box
   window is the implementer's choice (Darvas's boxes spanned weeks).
2. **"Rising volume" → 1.25× 50d average** on the breakout day (ours).
3. **Baseline stop at box bottom** is kinder than Darvas's "just below
   the breakout" stop; the tight mode implements his original.
4. **No pyramiding** into rising boxes (documented omission).
5. **Monthly formation** vs Darvas's daily review; exits can lag a
   breakdown by up to ~1 month (documented slippage).
6. **Universe:** PIT S&P 500 large-cap vs his all-cap new-high hunting.
7. **Tie order in top-30 ranking is not deterministic** (§6) — needs an
   explicit rule for exact reproducibility (the Oct 17 minervini fix
   pattern: sort by a defined key).

## 13. Pseudocode

```
INPUT: self-loaded daily OHLCV panel (S&P 500, 2015+); PIT membership via members_on("sp500", date)
box_top = High.rolling(60).max();  box_bot = Low.rolling(60).min()
crossed = Close > box_top.shift(1);  fresh_cross = crossed & ~crossed.shift(1)
fresh = fresh_cross.rolling(20, min_periods=1).max() > 0
vratio = Volume / Volume.rolling(50, min_periods=40).mean()
bo_vr = vratio.where(fresh_cross).rolling(20, min_periods=1).max()
bo_level = box_top.shift(1).where(fresh_cross).rolling(20, min_periods=1).max()
hi252 = High.rolling(252, min_periods=200).max()
near_high = box_top >= 0.90 * hi252
breakout = fresh & near_high & (bo_vr >= 1.25)
# monthly formation (from the 13th month-end):
for each month-end T:
    members = PIT S&P 500 members at T present in the panel
    stop_lvl = bo_level (tight) or box_bot (baseline), sampled at T
    qual = [t in members if breakout(T,t) and stop_lvl(T,t) not NaN and Close_m(T,t) > stop_lvl(T,t)]
    picks = top 30 of qual by bo_vr(T) desc;  B_m[T, picks] = 1/len(picks)
# honest next-open execution:
trade at the open of the trading day after T:
    overnight (close->open) accrues to the OLD position
    new position earns intraday (open->close) minus 2bps x half-turnover
    encode the exact honest daily return into X_d so runner B.shift(1)*(X-1) reproduces it
```
