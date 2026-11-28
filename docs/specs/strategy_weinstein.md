# Implementation Spec — Weinstein Stage Analysis

**File:** `strategy_weinstein.py` (class `Weinstein`)
**Source:** Stan Weinstein, "Secrets for Profiting in Bull and Bear
Markets" (Dow Jones-Irwin, 1988) — the 4-stage cycle read off the
30-week moving average.
**Replication status:** labeled reconstruction (NOT "verified
replication"). Weinstein published no backtest series — validation is
vs benchmarks (EW PIT S&P 500), reported honestly as such.
**Spec scope:** both modes, `weinstein_stage2` and
`weinstein_stage24_ls`. (`MODE_REGISTRY = {k: Weinstein for k in
MODE_PARAMS}` is filled after the class definition.)

## 1. Modes

| Mode | Sleeve | Rule |
|---|---|---|
| `weinstein_stage2` | long | Monthly: recent Stage-2 breakouts still above their rising 150d MA; top 30 by breakout volume ratio, equal-weight; cash (zero-return) when empty. Next-open execution, 2bps half-turnover cost. |
| `weinstein_stage24_ls` | ls | Long Stage-2 (0.5) / short Stage-4 (0.5), dollar-neutral; pead-style AlgoResult engine (no trade costs); paper short, no borrow costs. |

## 2. Universe (exact tickers and roles)

- **Dynamic holdings:** point-in-time S&P 500 members via
  `members_on("sp500", T)`; price/volume panel covers 786 S&P 500 names
  from 2015 (`data/sp500_ohlcv.parquet`).
- **Roles:** `MODE_PARAMS[mode]["tickers"] = {"cash": None}` — the
  single place for ticker roles; **cash is None**: empty signals sit in
  zero-return cash, NOT BIL. In `_run_open`, the cash sleeve earns
  exactly 0 (`(1.0 − b_hat.sum())` multiplies by 1.0).
- **SURVIVORSHIP NOTE (in-file):** membership is PIT, but delisted
  ever-members missing from FMP history cannot be traded — CAGRs are
  UPPER BOUNDS.

## 3. Data inputs and point-in-time timing

- Self-loaded: `load_ohlcv()` reads `data/sp500_ohlcv.parquet`
  (Close, Open, Volume; `ensure_cache`'d).
- `PIT_MANAGED_UNIVERSE = True` — the class loads its own panel; the
  runner supplies only a minimal frame. `run(S)` ignores S.
- Monthly formation dates: `trading_calendar.month_end(closes, "last")`
  — last-trading-day labels per calendar month.
- Breakout detection uses only data strictly before month-end T; volume
  ratios pre-T (PIT discipline per the docstring).

## 4. Signal computation

Parameters: `MA_LEN = 150` (30-week MA in trading days),
`SLOPE_WIN = 20` (~4 weeks), `FRESH_WIN = 65` trading days,
`VOL_MULT = 1.5`, `TOP_N = 30`, `GAMMA = 0.0002` (2bps half-turnover).

Daily panels (per date × ticker):
- `ma` = 150d rolling mean of closes (`min_periods=150`).
- `slope` = `ma / ma.shift(20) − 1` ("rising" = slope > 0,
  "declining" = slope < 0, over 20 trading days).
- `above` = close > ma.
- `crossed` = first cross above the MA: `above & ~above.shift(1)`
  (NaN shift → treated as not-above, so day 1 can count as a cross if
  above).
- `fresh` = a cross occurred within the trailing 65 trading days
  (`crossed.rolling(65).max() > 0`).
- `vavg` = 50d mean volume (`min_periods=40`); `vratio = volume / vavg`.
- `bo_vr` = max `vratio` on cross days within the trailing 65 days
  (the breakout day's volume ratio, carried forward).
- **Stage 2** = `fresh & above & (slope > 0) & (bo_vr ≥ 1.5)`.
- **Stage 4** = `(~above) & (slope < 0) & ma.notna()`.

Monthly formation (for T in months[8:] — the first 8 month-ends are
skipped for the 150d MA warmup):
- `members` = PIT S&P 500 members present in the panel.
- `s2` = members with Stage-2 true at T; `s4` = Stage-4 true at T.
- **Long leg:** top 30 of `s2` by `bo_vr` descending → weight
  `1/len(picks)` each (fewer than 30 qualifiers → more concentrated;
  zero qualifiers → zero row = cash that month).
- **Short leg (LS mode):** `shorts = s4[:TOP_N]` → weight `−0.5/len`
  each; long leg gets `0.5/len(picks)`.
- **CODE QUIRK — short leg is NOT conviction-ranked:** the long leg
  takes the top-30 by breakout volume ratio, but the short leg takes
  `s4[:30]` — the first 30 in `members_on` ordering (arbitrary member
  order), NOT ranked by anything. Stage-4 selection is effectively
  unordered; document as a code quirk (candidate for the fix wave).
- Dollar-neutral: long sleeve sums +0.5, short sleeve −0.5 (net 0,
  gross 1.0). Coverage stats recorded per month in `_coverage`.

## 5. Portfolio construction

- **Long-only mode (`_run_open`):** honest next-OPEN execution. Each
  formation month-end T maps to the next trading day's open
  (`trade_map`); the simulation compounds overnight (close→open) then
  intraday (open→close) returns. On trade days: holdings are
  marked to the open, the target is normalized (`w/s`), half-turnover
  `to = |w − b_open|.sum()/2` is charged `W ×= 1 − 0.0002×to`, and
  positions are set. Assets with non-finite open/close that day are
  zeroed and the target renormalized (slight up-weighting of the
  rest). `res.execution = "open"`; `res.equity_net` is the costed
  equity curve; `res.daily_turnover` recorded.
- **LS mode (`_run_ls`):** pead-style — monthly weights ffilled to
  daily, NO internal shift (Convention A; the runner's `B.shift(1)`
  applies the one-day lag — 2026-10-15 #145 fix), leading flat period
  trimmed. **No costs, no borrow costs, paper short.**
  `res.daily_turnover` is a **zeros series** (turnover not computed for
  LS — a reporting quirk, not a computed value).
- The returned `B_d`/`X_d` are trimmed to the first traded day.

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Stage-2 ranking | `bo_vr` descending; top 30 |
| Stage-2 ties | pandas `sort_values` order |
| Stage-4 selection | First 30 in member order (NOT ranked — quirk) |
| `bo_vr == 1.5` | `≥` → qualifies |
| `slope == 0` | Neither rising nor declining |
| Non-finite open/close on trade day | Weight zeroed, target renormalized |

## 7. Warmup, validity, and start of track record

- Daily warmup: 150 trading days for the MA; the formation loop skips
  the first 8 month-ends (`months[8:]`).
- No `compute_valid_start_date`; the track record starts at the first
  traded day (long mode) or first non-zero-weight day (LS mode).

## 8. Rebalance schedule and execution timing

- **Monthly formation** at month-end closes.
- **Long mode:** next-OPEN execution (positions effective at the next
  trading day's open; overnight gap from T's close is earned by the OLD
  portfolio). A breakdown exits at the next formation — one month of
  slippage vs Weinstein's immediate sale (documented).
- **LS mode:** Convention A — B[t] decided at close t, runner's shift
  gives next-day execution.
- **Costs:** long mode 2bps × half-turnover per rebalance
  (`GAMMA = 0.0002`, Maulin's standing realistic cost); LS mode none.

## 9. Panel contract

- **`PIT_MANAGED_UNIVERSE = True`** — the strategy loads
  `data/sp500_ohlcv.parquet` itself; the runner's panel is not used
  (the runner supplies a minimal frame).
- `DATA_SOURCES`: yahoo/fmp/fred empty; parquet sp500_ohlcv.parquet.
- Offline: `ensure_cache` builds/fetches the parquet if missing.

## 10. Worked example

At month-end T, PIT members with Stage-2 = 42 names. Rank by breakout
volume ratio; top 30 each get 1/30 ≈ 3.33%. (LS mode: the same 30 get
+0.5/30 each long; the first 30 Stage-4 names in member order get
−0.5/30 each short.) Positions trade at the next open (long mode) with
2bps half-turnover cost.

## 11. Reference results (for validation, not for fitting)

From `data/weinstein_validation_20261012.csv` (Oct 12, 2026
validation; episode decomposition not yet run):
- Modes' CAGR/Sharpe/MaxDD/turnover/avg-stage2-names are in that CSV;
  no headline figures are quoted in-file. Validation is vs the EW PIT
  S&P 500 benchmark, not vs a Weinstein-published series.
- Observed episodes (inferred attribution — needs review): Mar-2020
  (breakouts bought into February highs, MA-breakdown exits in
  March/April, then cash for the rebound's first leg); 2022 (repeated
  breakout-then-fail whipsaws; the LS short leg should cushion — check
  the mode spread).

## 12. Known deviations from the source

1. Weekly chart reading → daily 150d MA with 20d slope window.
2. "Heavy volume" → ≥ 1.5× 50d average share volume on the cross day.
3. "Long Stage-1 base" quality filter omitted (not robustly
   quantifiable); all breakouts ranked by volume ratio only.
4. Stage-3 topping not separately traded — exit is the MA breakdown
   (Weinstein's own sell trigger), with one-month formation slippage.
5. Monthly formation vs Weinstein's weekly chart review.
6. Universe: PIT S&P 500 large-cap vs his all-cap stock picking.
7. Cash earns 0% (not T-bills); LS short is paper (no borrow costs).

## 13. Pseudocode

```
INPUT: self-loaded sp500 OHLCV (Close, Open, Volume), PIT members_on
for each day x ticker:
    ma = MA150(close); slope = ma/ma[-20] - 1
    crossed = (close > ma) & first-cross; fresh = crossed within 65d
    bo_vr = max(volume/MA50(volume)) on cross days within 65d
    STAGE2 = fresh & above & slope>0 & bo_vr>=1.5
    STAGE4 = below & slope<0 & ma valid
for each month-end T (skip first 8):
    members = PIT sp500 members at T
    s2/s4 = members in STAGE2/STAGE4 at T
    LONG: top-30 s2 by bo_vr -> 1/N each (0 names -> cash=0% that month)
    LS:   longs +0.5/N; shorts = s4[:30] (UNORDERED quirk) -> -0.5/M each
LONG MODE:  trade at next open; cost 2bps x half-turnover; overnight+intraday compounding
LS MODE:    ffill monthly -> daily; Convention A (runner shifts); no costs
```
