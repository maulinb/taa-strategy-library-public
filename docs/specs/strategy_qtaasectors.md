# Implementation Spec — Sector Rotation (Faber QTAA-Sectors)

**File:** `strategy_qtaasectors.py` (class `SectorRotationQTAA`)
**Source:** Meb Faber (2006/2007/2013), "A Quantitative Approach to Tactical
Asset Allocation" — sector-rotation description via BestFolio
(https://bestfolio.app/strategies/sector-rotation); BestFolio TAA Scoreboard
Sep 2026 (https://bestfolio.app/blog/taa-scoreboard-2026-09).
**Replication status:** labeled reconstruction (the card is sparse on exact
rules; key choices assumed and validated against the Sep 2026 scoreboard —
see §11).
**Spec scope:** all 3 modes in `QTAASECTORS_MODE_REGISTRY`.

## 1. Modes

| Mode | `use_sma_filter` | `sector_sma_days` | Rule |
|---|---|---|---|
| `qtaa_sectors_top3_nofilter` | True | None | Top-3 by 12m ROC; 100% BIL when ^GSPC < 10m SMA. ("No Filter" = no *per-sector* filter — the market gate is ON; see §12.) |
| `qtaa_sectors_top3_smafilter` | True | 200 | As above, plus each held sector must close above its own 200-day SMA (card primary variant) |
| `qtaa_sectors_top3_truenofilter` | False | None | Top-3 by 12m ROC, equal weight, monthly, **no gates at all** (does not match the scoreboard; kept for comparison) |

Shared parameters: `top_n = 3`, `mom_months = 12`, `sma_months = 10`.

## 2. Universe (exact tickers and roles)

**Sector universe (role-less list, per mode):**
`XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY` — the classic pre-2015 8-SPDR set
(excludes XLB materials and the newer XLRE/XLC). The card says "8 US SPDR
sector ETFs" without naming them; this set is **assumed** (validated via
the scoreboard match, §11).

**Named ticker roles** (`_TICKERS`, identical for all modes):
`{"market": "^GSPC", "cash": "BIL"}` — `^GSPC` is the S&P 500 canary for
the 10-month SMA market gate; `BIL` is the cash fallback. `^GSPC` is a
Yahoo-downloadable ticker (in DATA_SOURCES yahoo list).

`self.investable = sectors ∪ {BIL}` (^GSPC is a signal-only ticker, not
held).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes (Yahoo): the 8 sectors + BIL + ^GSPC.
- **Signal calendar:** month-end = last trading day of each calendar month
  present in the panel (`groupby(to_period("M")).tail(1)`).
- **Momentum:** 12-month rate of change on month-end closes:
  `roc = prices_m.pct_change(12)`.
- **Market gate:** `mkt_m` = ^GSPC month-end closes;
  `mkt_sma = mkt_m.rolling(10).mean()`; `risk_on = mkt_m > mkt_sma`
  (**strict** — equal-to-SMA is risk-off).
- **Sector filter** (smafilter mode only): 200-day rolling mean of daily
  sector closes, reindexed to month-ends; a sector qualifies iff
  `prices_m > sec_sma` (strict) with non-NaN SMA.
- No lookahead: all signals use closes ≤ the signal month-end.

## 4. Signal computation (per month-end T)

1. If `use_sma_filter` and `risk_on[T]` is non-NaN and False → **100% BIL**
   for the month. (When `risk_on[T]` is NaN — warmup — the gate is
   **fail-open**: the strategy proceeds to rank. In practice
   `compute_valid_start_date` requires 13 monthly observations so the
   10m SMA is valid from the first live signal.)
2. Rank sectors by `roc[T]` descending, dropping NaN.
3. smafilter mode: keep only sectors with `P_m[T] > SMA200[T]`
   (non-NaN). Skipped sectors are **replaced by the next-ranked
   qualifier** (the ranking list is filtered, then the top-3 of the
   filtered list are taken).
4. `top = ranked[:3]`; if empty → 100% BIL.
5. Each picked sector gets `1/len(top)` — **if only 1–2 qualify, the
   weight concentrates** (1/2 each), it is not padded with cash.
6. Safety net: rows whose sector weights sum to something in (0, 1)
   (early-data underweight) get the remainder topped up in BIL.

## 5. Portfolio construction

Monthly rows: either 100% BIL (gate/filters) or `1/k` over the k ≤ 3
picked sectors (k = 3 in the no-filter modes whenever 3 sectors have valid
ROC). Rows always sum to 1.0 (asserted at 1e-10 in both monthly and daily
stages).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| ROC ranking ties | `sort_values(ascending=False)` — pandas default quicksort, **not stable**; ties resolve by input column order (the `sectors` list order as passed). Not an explicit deterministic tie-break — flagged. |
| Market gate equality | `mkt_m > mkt_sma` strict — equal is risk-off (→ cash) |
| Sector SMA equality | Strict `>` — equal is disqualified |
| Gate NaN (warmup) | Fail-open (proceeds to rank) |
| Fewer than 3 qualifiers | Concentrated `1/k`, no cash padding |

## 7. Execution-lag convention — FLAG

`run_daily_direct` builds `B_d` as
`monthly_weights.reindex(combined).ffill().shift(1)` — i.e. **the one-day
execution lag is baked into B inside the strategy** (B_d[t] = allocation
decided at the latest month-end strictly before t). `main()` consumes
`res.B` **without** an additional shift (`rets = (res.B * (res.X − 1))…`).
This differs from the pilot/PAA Convention A (unshifted decision weights
+ runner shift). **If the runner applies its own `B.shift(1)` to this
strategy's output, signals would be double-lagged.** The spec documents B
as returned (already lagged one day); verify runner handling before
quoting numbers — see Ambiguity flags.

## 8. Warmup, validity, and start of track record

- `min_history_months = max(mom_months, sma_months) + 1 = 13`.
- `compute_valid_start_date`: every sector needs ≥ 13 monthly observations;
  the track record starts at the latest such date (all 8 sectors + BIL in
  the stripped panel; ^GSPC needed only when the gate is on).
- **Panel contract:** no `prepare_panel` override. `run()` calls
  `self.strip_until_all_tickers_valid(S)` itself → the strategy consumes
  the runner's **default trim-to-common-valid-period panel**; signals are
  computed on the stripped panel, so the 12-month ROC warmup is
  panel-relative to the stripped start.
- Daily weights are forward-filled from the monthly signals; leading
  all-zero rows are trimmed by the runner.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at month-end closes. Fully rebalanced
  every month (top-3 re-picked; gate re-evaluated).
- **Signal → execution:** month-end signal → effective next trading day
  (§7 — one-day lag pre-applied in B_d). Positions held constant
  (forward-filled) until the next month-end.

## 10. Worked example

Month-end T = 2026-09-30. 12m ROC: XLK +32%, XLI +21%, XLF +18%, XLE +15%,
…; ^GSPC close > its 10m SMA → risk-on.
- `nofilter`: hold XLK/XLI/XLF at 1/3 each.
- `smafilter`: suppose XLF closes below its 200d SMA → hold XLK/XLI/XLE
  at 1/3 each (next-ranked qualifier replaces XLF).
- If ^GSPC < 10m SMA: all three gated modes hold 100% BIL;
  `truenofilter` still holds XLK/XLI/XLF.
Weights effective 2026-10-01.

## 11. Reference results (for validation, not for fitting)

From the docstring (window **2008-05-30 → 2026-10-08**):
**9.85% CAGR / 0.7476 Sharpe / −21.96% MaxDD** — mode attribution is
**unstated** in the docstring; context (scoreboard match) implies the
`qtaa_sectors_top3_nofilter` variant — flagged, confirm before quoting per
mode.

Scoreboard validation (2026-10-09): the 12m-ROC version reproduces the
BestFolio Sep 2026 scoreboard almost exactly — Sep 2026 ours +0.35% vs
scoreboard +0.10%; YTD 2026 ours +19.82% (+20.49% in the citation note) vs
+20.6%. A 3-month ROC version was **rejected** (Sep −4.63% / YTD +2.72%).
The scoreboard's "No Filter" label is interpreted as "no per-sector SMA
filter": the S&P 500 10m SMA market gate is REQUIRED to match (a truly
gateless 12m version gives YTD +30.0%, not +20.6% — the gate moved the
strategy to cash during the Q1-2026 selloff).

## 12. Known deviations / assumptions (labeled)

1. **8-sector universe assumed** (card says "8" without naming; excludes
   XLB/XLRE/XLC).
2. **12m ROC assumed** (validated against the scoreboard; 3m rejected).
3. **Cash = BIL assumed** (source does not name the cash vehicle).
4. **"No Filter" naming:** the mode named `qtaa_sectors_top3_nofilter`
   DOES apply the SPY 10m SMA market gate — the name means "no per-sector
   filter" only. The docstring explains this, but the bare mode name is
   misleading; `qtaa_sectors_top3_truenofilter` is the actually-gateless
   one.
5. Next-trading-day execution (library convention; card silent).

## 13. Pseudocode

```
INPUT: daily adjusted closes for 8 sectors + BIL + ^GSPC (stripped to common valid period)
P_m = month-end closes
roc = P_m.pct_change(12)
risk_on = (^GSPC month-end > 10m SMA of ^GSPC month-ends)      # strict
for each month-end T (from first date with 13 monthly obs per sector):
    if use_sma_filter and risk_on[T] is False (non-NaN):  B[T] = {BIL: 1.0}; continue
    ranked = sectors sorted by roc[T] desc (drop NaN)
    if sector_sma_days: ranked = [s for s in ranked if P_m[s][T] > SMA200[s][T]]
    top = ranked[:3]
    if not top:  B[T] = {BIL: 1.0}
    else:        B[T] = {s: 1/len(top) for s in top}
    if 0 < sum(B[T][sectors]) < 1: B[T][BIL] += 1 - sum   # underweight safety net
DAILY: B_d = monthly B ffill-shifted by 1 day (pre-lagged, §7); runner must NOT shift again
```

**Ambiguity flags:**
- **Reference-number mode attribution:** the 9.85%/0.7476/−21.96%
  (2008-05-30→2026-10-08) figure does not name its mode; treat as
  `nofilter` per scoreboard context, confirm before quoting.
- **Execution-lag convention** (§7): pre-shifted B vs the library's
  Convention A — verify runner behavior to avoid double-lagging.
- **Ranking ties** use unstable quicksort (§6), unlike the library's
  usual deterministic tie-breaks.
- `main()` downloads from 1998-01-01 via yfinance (standalone path) and
  consumes B without shifting — consistent with the pre-lagged B_d.
