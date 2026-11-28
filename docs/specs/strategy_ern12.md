# Implementation Spec — ERN 12-Signal Momentum (Early Retirement Now)

**File:** `strategy_ern12.py` (class `ERN12`)
**Source:** Early Retirement Now, "SWR Series Part 63: Momentum /
Trend-Following" (Nov 12, 2025),
https://earlyretirementnow.com/2025/11/12/momentum-trend-following-swr-series-part-63/
— implementation spec: https://github.com/wae505/momentum (README, MIT).
**Replication status:** FAITHFUL PORT of the repo's signal/allocation
rules, adapted from the repo's monthly engine to this library's monthly
month-end-signal / next-open execution convention. Not a replication of
ERN's own spreadsheet backtest.
**Spec scope:** the `ERN12` implementation and both modes in
`ERN12_MODE_REGISTRY` (aliased as `MODE_REGISTRY`).

## 1. Modes

| Mode | Base weights (equity, bond, gold) | Status |
|---|---|---|
| `ern12_base` | (0.70, 0.20, 0.10) | Repo spec |
| `ern12_aggressive` | (0.80, 0.15, 0.05) | Our extension — higher equity cap; NOT in the repo |

Both modes share the identical 12/14-signal engine; only the cascade base
weights differ.

## 2. Universe (exact tickers and roles)

Per the Oct 10, 2026 ticker-role convention, roles live in the registry:

- `equity` = **SPY** (S&P 500; repo: S&P 500 Total Return).
- `bond` = **IEF** (7–10Y Treasury TR; repo: DGS10-derived 10Y TR).
- `gold` = **GLD** (repo: GC=F futures pre-2004).
- `cash` = **BIL** (3M T-bills; repo: DTB3-derived cash) — the allocation
  remainder leg.
- `cash_signal` = **SHY** (1–3Y Treasury, from Jul 2002) — the
  excess-of-cash signal denominator. BIL only starts May 2007, so the
  momentum "beat cash" hurdle is measured against SHY while the cash
  *holding* remains BIL (documented deviation).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes for the five tickers above
  (`_load_prices` also drops weekend rows the panel carries).
- **Signal calendar:** month-end closes via `trading_calendar.month_end(px,
  "last")` — the actual last trading day of each calendar month.
- **Excess-of-cash series:** E = (asset / asset_first) / (SHY / SHY_first),
  computed on the month-end grid per asset (rebased within the available
  history).
- All signals use only data available at the month-end close — no
  lookahead.

## 4. Signal computation (per signal date T)

LOOKBACKS = (8, 9, 10) months. For each asset, 12 base signals — for each
n ∈ {8, 9, 10}:
- `sma{n}`: C_t > mean(C_{t−1} … C_{t−n}) — SMA crossover, raw price.
  (SMA = `closes.shift(1).rolling(n).mean()`, i.e. the n closes BEFORE t.)
- `pit{n}`: C_t > C_{t−n} — point-in-time, raw price.
- `sma{n}x`: E_t > mean(E_{t−1} … E_{t−n}) — SMA crossover on the
  excess-of-cash series.
- `pit{n}x`: E_t > E_{t−n} — point-in-time on the excess-of-cash series.

**Equities get 2 extra signals** (14 total):
- `avg2`: mean(C_t, C_{t−1}) > 9-month SMA of closes (AVG2_SMA_LOOKBACK =
  9 — documented assumption; the repo does not pin this SMA length, and 9
  is the median of 8/9/10).
- `avg2x`: same on the excess-of-cash series.

**NaN discipline:** every comparison is gated by `.where(ok)` where `ok`
requires the SMA and the lookback price to be non-NaN — a comparison
against missing history yields NaN, never 0. The combined signal per asset
is the row-wise mean of its 0/1 signals with `skipna=False`, so it is NaN
until EVERY signal is computable — the strategy emits no weights through
the warmup. Combined signals live in [0, 1].

## 5. Portfolio construction (per signal date T)

Hierarchical cascade (repo allocation logic) with base weights
(w_eq, w_bd, w_gd):

1. w_gold = w_gd × sig_gd;  unused_gd = w_gd × (1 − sig_gd)
2. w_equity = (w_eq + unused_gd) × sig_eq;
   unused_eq = (w_eq + unused_gd) × (1 − sig_eq)
3. w_bond = (w_bd + unused_eq) × sig_bd
4. w_cash = 1 − w_gold − w_equity − w_bond → BIL

Unused risk budget flows downhill (gold → equities → bonds → cash) instead
of piling into cash. Weights sum to exactly 1.0 (checked to 1e-8; hard
`RuntimeError` otherwise). No leverage.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Signal comparisons | Strict `>` throughout (C_t > SMA, C_t > C_{t−n}); equality → 0 (no momentum) |
| NaN in any signal input | Signal is NaN (not 0); combined mean uses `skipna=False` so one NaN poisons the row to NaN — no partial-signal months |
| Weight sums | Hard error on deviation beyond 1e-8 |
| Pre-history months | Zero weights (trimmed), not cash — the runner trims leading all-zero rows |

## 7. Signal-grid anatomy (paper-unique items)

- 12 signals per asset (14 for equities): the 3×2×2 lookback × style ×
  raw/excess grid plus 2 equity-only avg-2m signals.
- Excess-of-cash signals: momentum measured on the asset/SHY ratio, not
  just raw price — a stricter "beat cash" hurdle.
- Hierarchical cascade: unused_gold → equities → bonds → cash, rather
  than independent per-asset scaling.
- `ern12_aggressive` (80/15/5) is our own extension, not in the repo.

## 8. Warmup, validity, and start of track record

- **Warmup is the signal grid's warmup:** the longest leg needs 10
  month-ends plus the 9m SMA history; the first valid combined signal
  requires all 12/14 signals computable. The pre-history trim keeps
  B from the first month with non-zero weights
  (`B.loc[first:].reindex(months).ffill().fillna(0.0)`).
- `run_daily_direct` computes the monthly weights on the full input panel,
  then slices the price panel to the first active month for X.
- **Panel contract (Oct 18, 2026):** NON-DEFAULT — the strategy needs the
  FULL UNTRIMMED panel. Reason: the 8/9/10-month signal grid consumes
  genuine pre-trim history (SHY from 2002, GLD from Nov 2004; the
  common-valid trim is bound by BIL at 2007-05-30). Trimming before signal
  computation restarts the 10-month warmup at the trim date: the Oct 17
  runner output starts 2008-03-31 (exactly 10 month-ends after the
  2007-05-30 trim) vs ~2007-05 achievable on the full panel, where the
  signals are already warm when BIL becomes available. The strategy
  computes on full history and trims its own track record.
  **Code follow-up pending:** a `prepare_panel` override requesting the
  full panel. Do NOT modify strategy code.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. The cascade weights are recomputed at
  every month-end with a valid combined signal.
- **Signal → execution:** Convention A — B holds decision-date weights
  (`B_m.reindex(px.index).ffill()`, no inner shift); the runner's
  `B.shift(1)` applies the one-day execution lag. No intra-month trading;
  weights forward-filled daily.
- **Daily returns accounting:** r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1).

## 10. Worked example

`ern12_base` (70/20/10) at month-end T. Suppose the combined signals are:
sig_eq = 10/14 ≈ 0.714, sig_bd = 8/12 ≈ 0.667, sig_gd = 3/12 = 0.25.
- w_gold = 0.10 × 0.25 = 0.0250; unused_gd = 0.0750
- w_equity = (0.70 + 0.0750) × 0.714 = 0.5536; unused_eq = 0.7750 × 0.286 = 0.2214
- w_bond = (0.20 + 0.2214) × 0.667 = 0.2810
- w_cash = 1 − 0.0250 − 0.5536 − 0.2810 = 0.1404 → BIL
Weights sum to 1.0, take effect the next trading day, held all month.

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv` — the Oct 17, 2026 full-library run
(file written 2026-10-18). NOTE: these windows start 2008-03-31,
reflecting the runner's pre-trim path (§8).

| Mode | Window (runner) | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `ern12_base` | 2008-03-31 → 2026-10-16 | 8.76% | 0.949 | −14.46% |
| `ern12_aggressive` | 2008-03-31 → 2026-10-16 | 9.15% | 0.904 | −16.15% |

Repo README validation (Aug 2000 – Jan 2026): 4.3% ann. return, 5.4% vol,
0.81 Sharpe, −11.4% MaxDD vs 70/20/10 buy-and-hold 3.8% / 7.8% / 0.52 /
−35.5%; 2008 +1.3%, 2020 −4.2%, 2022 −6.8%. Our window starts later (GLD
Nov 2004; no GC=F pre-history). Strategy-specific validation CSV:
`data/ern12_validation.csv` (written by `__main__`).

## 12. Known deviations from the paper / write-up

1. **Bond leg:** IEF (7–10Y Treasury ETF) vs the repo's DGS10-derived 10Y
   total-return series.
2. **Gold history:** GLD from Nov 2004 (repo used GC=F futures pre-2004),
   so our backtest starts ~Sep 2005 on the full panel, not Aug 2000.
3. **Costs:** the repo models 0.03% expense ratios + 0.03%/rebalance; we
   model no costs (library convention).
4. **avg-2m SMA length:** 9 months is our documented assumption (repo does
   not pin it).
5. **Cash roles:** SHY (from Jul 2002) as the excess-of-cash signal
   denominator; BIL (from May 2007) as the cash holding.
6. **Execution:** adapted to the library's month-end-signal / next-open
   convention.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for [SPY, IEF, GLD, BIL, SHY]   # FULL panel — §8
ME = month-end closes ("last" trading day of each month)
for each asset a in {SPY, IEF, GLD}:
    E_a = (ME_a / ME_a.first) / (ME_SHY / ME_SHY.first)      # excess-of-cash
    for n in (8, 9, 10):
        sma_n  = (ME_a[t] > mean(ME_a[t−1..t−n]))            # NaN if history missing
        pit_n  = (ME_a[t] > ME_a[t−n])
        sma_nx = (E_a[t]  > mean(E_a[t−1..t−n]))
        pit_nx = (E_a[t]  > E_a[t−n])
    if a == SPY:  avg2  = (mean(ME[t],ME[t−1]) > 9m SMA of ME)
                  avg2x = same on E
    sig_a(t) = mean of the 0/1 signals, skipna=False          # NaN until ALL computable
for each month-end t with all three sig_a(t) non-NaN:         # cascade
    w_gd = G_base × sig_gd;          ug = G_base × (1 − sig_gd)
    w_eq = (E_base + ug) × sig_eq;   ue = (E_base + ug) × (1 − sig_eq)
    w_bd = (B_base + ue) × sig_bd
    w_cash = 1 − w_gd − w_eq − w_bd                           # → BIL
    emit w for t                                             # Convention A
trim B to first non-zero month; daily ffill; runner applies the 1-day lag (B.shift(1))
portfolio daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```
